import time
from datetime import datetime, timedelta, date

import pandas as pd

from src.collector.api_caller import get_weather_data
from src.collector.data_parser import parse_weather_data_with_pandas
from src.db_handler import insert_dataframe_to_db

# 요구사항 1, 2: 관측 지점과 요인 정보 설정
# {stn 변수값: '지점명'} 형식의 딕셔너리
STATIONS = {
    '590': '과천',
    '425': '남현',
    '509': '관악',
    '116': '관악(레)',
    '434': '안양',
    '572': '성남'
}

# API별 원본 컬럼명과 최종 컬럼명을 매핑
VAR_INFO = {
    'TA': {'AVG': 'ta_avg', 'MAX': 'ta_max', 'MIN': 'ta_min'}, # 기온
    'HM': {'AVG': 'hm_avg'},                                   # 습도
    'WD': {'WS1': 'ws1_avg'}                                   # 풍속 (원본 컬럼명 WS1)
}

pd.set_option('display.max_columns', None)


def collect_for_station(stn_id: str, var_type: str, start_dt: datetime, end_dt: datetime) -> pd.DataFrame:
    """
    지정된 관측소와 데이터 종류(var)의 데이터를 수집하여 DataFrame으로 반환합니다.
    """
    print(f"\n===== 관측소 ID: {stn_id}, 데이터: {var_type} 수집 시작 =====")
    current_dt = start_dt
    all_station_dfs = []

    while current_dt <= end_dt:
        tm_value = current_dt.strftime("%Y%m%d%H") + "00"

        print(f"  -> {stn_id}({var_type}): {tm_value} 데이터 처리 중...")

        # 수정: get_weather_data 호출 시 var_type 전달
        raw_text = get_weather_data(tm_value, stn_id, var_type)

        if raw_text:
            # 수정: 새롭고 유연한 파서 함수 이름으로 변경
            df_hourly = parse_weather_data_with_pandas(raw_text)
            if not df_hourly.empty:
                all_station_dfs.append(df_hourly)

        current_dt += timedelta(hours=1)
        time.sleep(0.1) # API 부하 방지 (0.1초로 조정)

    if not all_station_dfs:
        return pd.DataFrame()

    final_df = pd.concat(all_station_dfs, ignore_index=True)
    print(f"===== 관측소 ID: {stn_id}, 데이터: {var_type} 수집 완료 ({len(final_df)}개) =====")
    return final_df


def main() -> pd.DataFrame:
    today = date.today()
    yesterday = today - timedelta(days=1)
    start_dt = datetime.combine(yesterday, datetime.min.time())
    end_dt = start_dt.replace(hour=23)

    print(f"데이터 수집 기간: {start_dt} ~ {end_dt}")

    all_station_dfs = []

    for stn_code, stn_name in STATIONS.items():
        print(f"\n===== 관측소: {stn_name}({stn_code}) 데이터 수집 시작 =====")

        station_hourly_data = []
        current_dt = start_dt
        while current_dt <= end_dt:
            tm_value = current_dt.strftime("%Y%m%d%H")
            print(f"  -> {tm_value} 데이터 처리 중...")

            merged_data_row = {}

            for var_code, column_mapping in VAR_INFO.items():
                raw_text = get_weather_data(tm_value + "00", stn_code, var_code)
                time.sleep(0.1)

                if not raw_text:
                    continue

                df_hourly = parse_weather_data_with_pandas(raw_text)

                if not df_hourly.empty:
                    # ✨ 1. observed_date를 딕셔너리에 추가하는 로직
                    if 'observed_date' not in merged_data_row and 'observed_date' in df_hourly.columns:
                        merged_data_row['observed_date'] = df_hourly['observed_date'].iloc[0]

                    df_hourly.rename(columns=column_mapping, inplace=True)

                    for new_col in column_mapping.values():
                        if new_col in df_hourly.columns:
                            merged_data_row[new_col] = df_hourly[new_col].iloc[0]

            # observed_date가 있는 행만 최종 리스트에 추가
            if 'observed_date' in merged_data_row:
                station_hourly_data.append(merged_data_row)

            current_dt += timedelta(hours=1)

        if not station_hourly_data:
            print(f"관측소 {stn_name}({stn_code})에서 수집된 데이터가 없습니다.")
            continue

        station_df = pd.DataFrame(station_hourly_data)

        station_df['id'] = f'urn:climate:evaluation:temperatureDisaster:{stn_code}'
        station_df['type'] = 'TemperatureDisaster'

        # ✨ 2. 최종 컬럼 목록에 'observed_date'가 포함되어 있는지 확인
        final_columns = [
            'id', 'type', 'ta_avg', 'ta_max', 'ta_min', 'hm_avg', 'ws1_avg', 'observed_date'
        ]

        existing_final_columns = [col for col in final_columns if col in station_df.columns]
        station_df = station_df[existing_final_columns]

        all_station_dfs.append(station_df)
        print(f"===== 관측소: {stn_name}({stn_code}) 데이터 수집 완료 ({len(station_df)}개) =====")

    if all_station_dfs:
        final_df = pd.concat(all_station_dfs, ignore_index=True)
        print(f"\n✅ 총 {len(final_df)}개의 데이터를 성공적으로 수집했습니다.")
        return final_df
    else:
        print("\n❌ 수집된 데이터가 없습니다. 빈 데이터프레임을 반환합니다.")
        return pd.DataFrame()


# 이 스크립트가 메인으로 실행될 때 main() 함수를 호출
if __name__ == "__main__":
    collected_df = main()

    if not collected_df.empty:
        print("\n[ 최종 수집된 데이터프레임 정보 ]")
        collected_df.info()
        print("\n[ 데이터프레임 상위 5개 ]")
        print(collected_df.head())

        print("\n[ 데이터베이스에 데이터 삽입 시작 ]")
        insert_dataframe_to_db(df=collected_df, table_name='kma_api_collector')