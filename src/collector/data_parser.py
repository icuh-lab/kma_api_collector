import pandas as pd
import io

def parse_weather_data_with_pandas(raw_text: str):
    """
    어떤 종류의 데이터든 헤더를 동적으로 읽어 파싱하고,
    '#'로 시작하는 모든 주석을 무시하며 순수 데이터만 읽어옵니다.
    """
    if not raw_text.strip():
        return pd.DataFrame()

    lines = raw_text.strip().split('\n')
    header_line = ""
    for line in lines:
        if "YYMMDDHHMI" in line:
            # 주석 기호('#')와 앞뒤 공백을 제거하여 순수한 헤더 텍스트만 추출
            header_line = line.replace('#', '').strip()
            break

    if not header_line:
        print("에러: 헤더 라인을 찾을 수 없습니다.")
        return pd.DataFrame()

    original_headers = header_line.split()

    unique_headers = []
    counts = {}
    for header in original_headers:
        counts[header] = counts.get(header, 0) + 1
        if counts[header] > 1:
            unique_headers.append(f"{header}_{counts[header]}")
        else:
            unique_headers.append(header)

    # ✨ --- 이 부분이 수정되었습니다 --- ✨
    df = pd.read_csv(
        io.StringIO(raw_text),
        comment='#',  # '#' 문자로 시작하는 라인을 주석으로 처리하여 무시합니다.
        sep='\s+',    # 공백(하나 이상)을 기준으로 컬럼을 분리합니다.
        header=None,  # 원본 데이터에 헤더가 없다고 알려줍니다.
        names=unique_headers # 위에서 직접 만든 컬럼명을 사용합니다.
    )
    # ✨ --- 여기까지 수정 --- ✨

    if 'YYMMDDHHMI' in df.columns:
        df['observed_date'] = pd.to_datetime(df['YYMMDDHHMI'], format='%Y%m%d%H%M')

    return df