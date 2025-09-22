import requests
import requests.exceptions

DOMAIN = 'https://apihub.kma.go.kr/api/typ01/url/awsh.php?'
AUTH_KEY = 'authKey=MD3h5g2RTZC94eYNkc2QLw'

# api 호출 함수
def get_weather_data(tm_value: str, stn_id: str, var: str):
    """
    주어진 시간(YYYYMMDDHHMI)의 날씨 데이터를 요청하고 raw text로 반환한다.

    :param tm_value: 'YYYYMMDDHHMI' 형식의 시간 문자열
    """

    # URL 세팅
    params = f'var={var}&tm={tm_value}&stn={stn_id}&disp=0&help=1&'
    url = DOMAIN + params + AUTH_KEY

    try:
        # 1. API를 실제로 호출합니다.
        response = requests.get(url)
        response.raise_for_status() # HTTP 에러 발생 시 예외 발생

        return response.text
    except requests.exceptions.RequestException as e:
        print(f"API 호출 중 에러 발생 (시간: {tm_value}, 관측소: {stn_id}): {e}")
        return None