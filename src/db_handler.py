import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sshtunnel import SSHTunnelForwarder


def get_db_engine():
    """
    환경변수에 따라 DB 연결 엔진과 SSH 터널 서버 객체를 반환합니다.
    """
    load_dotenv()

    env = os.getenv("EXECUTION_ENV", "local")
    print(f"--- 실행 환경: {env} ---")

    engine = None
    server = None  # server 객체를 미리 None으로 초기화

    try:
        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_port = int(os.getenv("DB_PORT"))
        db_name = os.getenv("DB_NAME")

        if env == "production":
            print("운영 환경으로 판단하여 RDS에 직접 접속합니다.")
            conn_str = f'mysql+pymysql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}'
            engine = create_engine(conn_str)
            # 운영 환경에서는 터널이 없으므로 server는 None인 상태로 반환됨

        else:  # local 또는 다른 모든 환경
            print("로컬 환경으로 판단하여 SSH 터널링을 시작합니다.")
            ssh_host = os.getenv("SSH_HOST")
            ssh_port = int(os.getenv("SSH_PORT"))
            ssh_user = os.getenv("SSH_USER")
            ssh_pkey = os.getenv("SSH_PKEY")  # PKEY 경로를 .env에 지정

            # with 구문 대신, 직접 객체를 생성하고 시작
            server = SSHTunnelForwarder(
                (ssh_host, ssh_port),
                ssh_username=ssh_user,
                ssh_pkey=ssh_pkey,
                remote_bind_address=(db_host, db_port)
            )
            server.start()
            print(f"SSH 터널이 포트 {server.local_bind_port}로 연결되었습니다.")

            local_port = server.local_bind_port
            conn_str = f'mysql+pymysql://{db_user}:{db_password}@127.0.0.1:{local_port}/{db_name}'
            engine = create_engine(conn_str)

        # 성공 시 engine과 server 객체를 함께 반환
        return engine, server

    except Exception as e:
        print(f"DB 연결 설정 중 오류 발생: {e}")
        # 오류 발생 시 생성된 server 객체가 있다면 종료
        if server:
            server.stop()
        return None, None


def insert_dataframe_to_db(df: pd.DataFrame, table_name: str):
    """
    주어진 데이터프레임을 지정된 테이블에 삽입하고, 리소스를 안전하게 해제합니다.
    명시적인 트랜잭션 관리를 통해 데이터 누락을 방지합니다.
    """
    if df.empty:
        print("삽입할 데이터가 없습니다.")
        return

    engine, tunnel = get_db_engine()

    if engine is None:
        print("DB 엔진을 생성할 수 없어 데이터 삽입을 중단합니다.")
        return

    try:
        # engine.connect()로 커넥션을 얻고, with 구문으로 자동 관리
        with engine.connect() as connection:
            # connection.begin()으로 트랜잭션을 시작하고, with 구문으로 자동 커밋/롤백
            with connection.begin() as transaction:
                try:
                    # to_sql의 connection으로 engine이 아닌 connection 객체를 전달
                    df.to_sql(name=table_name, con=connection, if_exists='append', index=False)
                    # 이 블록이 문제없이 끝나면 transaction.commit()이 자동으로 호출됩니다.
                    print(f"✅ {len(df)}개의 데이터를 '{table_name}' 테이블에 성공적으로 삽입 준비 완료 (커밋 대기).")
                except Exception as e:
                    print(f"❌ 데이터 삽입 중 오류 발생, 트랜잭션을 롤백합니다: {e}")
                    transaction.rollback()  # 오류 발생 시 명시적 롤백 (with 구문이 자동으로 해주기도 함)
                    raise

    except Exception as e:
        print(f"❌ 데이터베이스 작업 중 최종 오류 발생: {e}")

    finally:
        # 작업 성공/실패 여부와 관계없이 항상 리소스 해제
        if engine:
            engine.dispose()
            print("DB 엔진 연결이 해제되었습니다.")

        if tunnel:
            tunnel.stop()
            print("SSH 터널 연결이 종료되었습니다.")