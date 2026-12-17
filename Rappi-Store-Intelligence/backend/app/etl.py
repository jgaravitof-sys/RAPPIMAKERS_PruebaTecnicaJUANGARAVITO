"""Reproducible ETL for the supplied wide CSV availability exports."""
from pathlib import Path
import json, re
import numpy as np
import pandas as pd

TZ = "America/Bogota"
METRIC = "synthetic_monitoring_visible_stores"
EXPECTED_SECONDS = 10
COL_RE = re.compile(r"^[A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2} 2026 \d{2}:\d{2}:\d{2} GMT[+-]\d{4} \(hora estándar de Colombia\)$")

def load_raw(raw_dir: Path):
    files = sorted(Path(raw_dir).glob('*.csv'))
    records, invalid_columns, invalid_values, metrics = [], [], 0, set()
    for path in files:
        frame = pd.read_csv(path)
        if frame.shape[0] != 1 or len(frame.columns) < 5:
            raise ValueError(f"Estructura inesperada en {path.name}: {frame.shape}")
        if 'metric (sf_metric)' not in frame.columns:
            raise ValueError(f"No existe la columna de métrica en {path.name}")
        metrics.update(frame['metric (sf_metric)'].dropna().astype(str).unique())
        metric_values = frame['metric (sf_metric)'].dropna().astype(str).unique()
        if len(metric_values) != 1 or metric_values[0] != METRIC:
            raise ValueError(f"Métrica no soportada en {path.name}: {metric_values}")
        row = frame.iloc[0]
        for col in frame.columns[4:]:
            try:
                # Source columns explicitly include GMT-0500; parse and retain original text.
                ts = pd.to_datetime(col, format='%a %b %d %Y %H:%M:%S GMT%z (hora estándar de Colombia)', utc=True)
            except Exception:
                invalid_columns.append({'file': path.name, 'column': str(col)})
                continue
            raw_value = row[col]
            value = pd.to_numeric(raw_value, errors='coerce')
            if pd.isna(value): invalid_values += 1
            records.append({'timestamp_utc': ts, 'value': value, 'source_file': path.name, 'source_column': col})
    if not records: raise ValueError('No se encontraron observaciones válidas.')
    return pd.DataFrame(records), files, invalid_columns, invalid_values, sorted(metrics)

def run_etl(raw_dir: Path, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    raw, files, invalid_cols, invalid_values, metrics = load_raw(raw_dir)
    raw_count = len(raw)
    valid = raw.dropna(subset=['value']).copy()
    valid['value'] = pd.to_numeric(valid['value'], errors='coerce')
    dup = valid.groupby('timestamp_utc')['value'].agg(count='size', unique_values='nunique', min_value='min', max_value='max')
    conflicts = dup[dup.unique_values > 1]
    # Deterministic policy: identical duplicates collapse; conflicts use median and are explicitly reported.
    grouped = valid.groupby('timestamp_utc')['value'].agg(value='median', duplicate_count='size', distinct_values='nunique').reset_index()
    grouped['timestamp'] = grouped['timestamp_utc'].dt.tz_convert(TZ)
    grouped = grouped.sort_values('timestamp').reset_index(drop=True)
    grouped['date'] = grouped['timestamp'].dt.strftime('%Y-%m-%d')
    grouped['time'] = grouped['timestamp'].dt.strftime('%H:%M:%S')
    grouped['hour'] = grouped['timestamp'].dt.hour
    grouped['minute'] = grouped['timestamp'].dt.minute
    grouped['day_of_week'] = grouped['timestamp'].dt.day_name()
    grouped['timestamp_utc'] = grouped['timestamp_utc'].astype(str)
    grouped['timestamp'] = grouped['timestamp'].astype(str)
    clean = grouped[['timestamp','timestamp_utc','value','date','time','hour','minute','day_of_week','duplicate_count','distinct_values']]
    clean.to_csv(output_dir/'availability_clean.csv', index=False)
    # All resamples preserve counts; empty bins stay empty and are not interpolated.
    indexed = clean.copy(); indexed['timestamp'] = pd.to_datetime(indexed['timestamp']); indexed=indexed.set_index('timestamp')
    for freq, name in [('1min','availability_1min.csv'),('5min','availability_5min.csv'),('1h','availability_hourly.csv')]:
        agg=indexed['value'].resample(freq).agg(['mean','min','max','count']).rename(columns={'mean':'value','count':'observations'})
        agg['expected_observations']=int(pd.Timedelta(freq).total_seconds()/EXPECTED_SECONDS)
        agg['coverage_pct']=(agg['observations']/agg['expected_observations']*100).clip(upper=100).round(2)
        agg.reset_index().to_csv(output_dir/name,index=False)
    # Full expected 10-second grid and exact temporal gaps.
    utc_index=pd.DatetimeIndex(pd.to_datetime(clean['timestamp_utc'],utc=True))
    expected=pd.date_range(utc_index.min(),utc_index.max(),freq=f'{EXPECTED_SECONDS}s')
    missing=expected.difference(utc_index)
    diffs=utc_index.to_series().diff().dt.total_seconds()
    gap_rows=[]
    for i, seconds in enumerate(diffs.to_numpy()):
        if pd.notna(seconds) and seconds > EXPECTED_SECONDS:
            end=utc_index[i]; start=utc_index[i-1]
            gap_rows.append({'start_local':str(start.tz_convert(TZ)),'end_local':str(end.tz_convert(TZ)), 'missing_expected':int(seconds/EXPECTED_SECONDS)-1,'duration_seconds':float(seconds-EXPECTED_SECONDS)})
    pd.DataFrame(gap_rows).to_csv(output_dir/'temporal_gaps.csv',index=False)
    # Hour/day profile and daily coverage
    local_index=pd.DatetimeIndex(pd.to_datetime(clean['timestamp']))
    profile=pd.DataFrame({'value':clean['value'].values,'hour':local_index.hour,'date':clean['date'].values,'day_of_week':clean['day_of_week'].values})
    profile.groupby('hour').value.agg(mean='mean',median='median',min='min',max='max',observations='count').reset_index().to_csv(output_dir/'hourly_profile.csv',index=False)
    daily=profile.groupby('date').value.agg(mean='mean',median='median',min='min',max='max',observations='count').reset_index()
    daily['expected_observations']=8640
    daily['coverage_pct']=(daily.observations/daily.expected_observations*100).round(2)
    daily.to_csv(output_dir/'daily_summary.csv',index=False)
    # Anomalies: robust MAD of consecutive percentage changes, plus gaps separately.
    values=clean['value'].astype(float)
    pct=values.pct_change()*100
    med=pct.median(); mad=(pct-med).abs().median()
    threshold=max(10.0, 6*1.4826*mad) if pd.notna(mad) else 10.0
    anomaly_mask=np.isfinite(pct.to_numpy()) & (pct.abs().to_numpy()>threshold)
    anomalies=[]
    for i in np.where(anomaly_mask)[0]:
        anomalies.append({'timestamp':clean.iloc[i]['timestamp'],'value':float(values.iloc[i]),'previous_value':float(values.iloc[i-1]),'change_pct':float(pct.iloc[i]),'change_abs':float(values.iloc[i]-values.iloc[i-1]),'kind':'abrupt_change','threshold_pct':float(threshold)})
    pd.DataFrame(anomalies).to_csv(output_dir/'anomalies.csv',index=False)
    # Data-quality report
    conflicts_rows=int((dup['count']-1).sum())
    duplicate_rows=raw_count-len(dup)
    zeros=int((values==0).sum()); negatives=int((values<0).sum())
    coverage=len(utc_index)/len(expected)*100
    daily_records=daily.to_dict(orient='records')
    report={
      'metric':METRIC,'files_total':len(files),'records_original':raw_count,'records_valid':len(valid),'records_unique':len(clean),
      'duplicate_rows':int(duplicate_rows),'duplicate_pct':round(duplicate_rows/raw_count*100,3) if raw_count else 0,
      'conflicting_timestamps':int(len(conflicts)),'conflicting_duplicate_rows':int((conflicts['count']-1).sum()) if len(conflicts) else 0,
      'null_values':int(raw['value'].isna().sum()),'non_numeric_values':int(invalid_values),'invalid_timestamp_columns':len(invalid_cols),
      'invalid_timestamp_examples':invalid_cols[:20],'negative_values':negatives,'zero_values':zeros,
      'min_timestamp_local':str(pd.Timestamp(clean.iloc[0]['timestamp'])),'max_timestamp_local':str(pd.Timestamp(clean.iloc[-1]['timestamp'])),
      'expected_frequency_seconds':EXPECTED_SECONDS,'observed_frequency_mode_seconds':float(diffs.mode().iloc[0]),
      'expected_grid_observations':int(len(expected)),'missing_expected_timestamps':int(len(missing)),'temporal_coverage_pct':round(coverage,3),
      'gap_intervals':len(gap_rows),'gap_missing_observations':int(sum(x['missing_expected'] for x in gap_rows)),
      'max_gap_seconds_between_observations':float(diffs.max()),'anomalies_detected':len(anomalies),'anomaly_pct_threshold':float(threshold),
      'value_min':float(values.min()),'value_max':float(values.max()),'value_mean':float(values.mean()),'value_median':float(values.median()),
      'daily_coverage':daily_records,'timezone':'America/Bogota','timezone_source':'GMT-0500 in original CSV headers',
      'limitations':['El dataset contiene una métrica agregada; no identifica tiendas individuales.','Los huecos son ausencia de observación, no valores cero.','La cobertura global usa una malla de 10 segundos desde el primer hasta el último timestamp.','La media corresponde a observaciones disponibles y no está ponderada por tiempo.','Los eventos estadísticos no establecen causas operativas.'],
      'duplicate_policy':'Duplicados idénticos colapsados; si hay conflicto se conserva mediana y se reporta explícitamente.'
    }
    (output_dir/'data_quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (output_dir/'processed_manifest.json').write_text(json.dumps({'source_files':[p.name for p in files],'metric':metrics,'rows':len(clean)},ensure_ascii=False,indent=2),encoding='utf-8')
    return report

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    result=run_etl(root/'data/raw',root/'data/processed')
    print(json.dumps(result,ensure_ascii=False,indent=2))
