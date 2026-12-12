from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="요일역 | 2팀", layout="wide")
st.markdown("""
<style>
.block-container {max-width:1180px; padding-top:3.2rem}
[data-testid="stMetric"] {border:1px solid #93a8b755; border-radius:14px; padding:16px}
[data-testid="stMetricValue"] {font-size:1.65rem}
h1 {letter-spacing:-.05em}
</style>""", unsafe_allow_html=True)

열 = {
    "USE_YMD": "사용일자",
    "SBWY_ROUT_LN_NM": "호선명",
    "SBWY_STNS_NM": "역명",
    "GTON_TNOPE": "승차총승객수",
    "GTOFF_TNOPE": "하차총승객수",
}

@st.cache_data(ttl=900, show_spinner=False)
def 날짜별_조회(사용일자, 인증키):
    일자 = 사용일자.strftime("%Y%m%d")
    자료 = []
    시작 = 1
    while True:
        끝 = 시작 + 999
        url = f"http://openapi.seoul.go.kr:8088/{인증키}/json/CardSubwayStatsNew/{시작}/{끝}/{일자}"
        response = requests.get(url, timeout=12)
        response.raise_for_status()
        data = response.json()
        result = data.get("CardSubwayStatsNew")
        if result is None:
            코드 = data.get("RESULT", {}).get("CODE")
            if 코드 == "INFO-200" and 시작 == 1:
                return pd.DataFrame()
            raise ValueError("API 응답 오류")
        행 = result.get("row", [])
        자료.extend(행)
        전체 = int(result["list_total_count"])
        if len(자료) >= 전체:
            break
        if not 행:
            raise ValueError("불완전한 API 응답")
        시작 += len(행)

    if not 자료:
        return pd.DataFrame()
    표 = pd.DataFrame(자료)[list(열)].rename(columns=열)
    for 이름 in ["승차총승객수", "하차총승객수"]:
        표[이름] = pd.to_numeric(표[이름], errors="coerce")
    표["총승객수"] = 표["승차총승객수"] + 표["하차총승객수"]
    return 표


def 하루(일자):
    try:
        표 = 날짜별_조회(일자, 인증키)
        if 표.empty:
            return None, "자료 미제공"
        if not 표["사용일자"].astype(str).eq(일자.strftime("%Y%m%d")).all():
            return None, "조회 날짜 불일치"
        표 = 표.drop_duplicates()
        표 = 표[(표["승차총승객수"] >= 0) & (표["하차총승객수"] >= 0)]
        return 표.groupby(["역명", "호선명"])["총승객수"].sum(min_count=1), ""
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return None, "통신 또는 인증 오류"


def 집계(일별):
    평일 = 일별.loc[:, [d.weekday() < 5 for d in 일별]].mean(axis=1)
    주말 = 일별.loc[:, [d.weekday() >= 5 for d in 일별]].mean(axis=1)
    표 = pd.DataFrame({"평일": 평일, "주말": 주말})
    표["차이"] = 주말 - 평일
    표["변화율(%)"] = 표["차이"].div(평일.where(평일 > 0)) * 100
    표["차이 크기"] = 표["차이"].abs()
    return 표


def 보고서(결과, 기간, 범위, 추천, 기준):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont
    파일 = BytesIO()
    pdf = Canvas(파일, pagesize=(595, 842))
    pdf.setTitle("요일역 - 서울 지하철 이용 패턴 분석")
    경로 = Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf")
    if 경로.exists():
        글꼴 = "NanumGothic"
        pdfmetrics.registerFont(TTFont(글꼴, str(경로)))
    else:
        글꼴 = "HYSMyeongJo-Medium"
        pdfmetrics.registerFont(UnicodeCIDFont(글꼴))

    def 글(x, y, 문구, 크기=11, 색="#1B3348", 폭=495):
        pdf.setFillColor(색)
        길이 = pdfmetrics.stringWidth(문구, 글꼴, 크기)
        pdf.setFont(글꼴, 크기 * min(1, 폭 / max(길이, 1)))
        pdf.drawString(x, y, 문구)

    글(48,785,"요일역    /    후보 역 비교",23,"#08766D")
    글(48,745,f"{기간}    ·    {범위}    ·    {기준}")
    글(48,703,f"첫 번째 후보    {추천.index[0]}",17)
    글(48,667,"승차와 하차를 더한 하루 평균입니다. 실제 혼잡도와 다를 수 있습니다.")
    for x,제목 in zip([48,270,367,464],["역과 호선","평일","주말","주말 - 평일"]):
        글(x,620,제목,11,"#08766D")
    for i,(역,행) in enumerate(추천.head(15).iterrows()):
        y=585-i*30
        글(48,y,역,폭=210)
        for x,항목 in zip([270,367,464],["평일","주말","차이"]):
            글(x,y,f"{행[항목]:,.1f}",폭=86)
    글(48,105,f"후보 {len(추천)}곳 중 상위 {min(15,len(추천))}곳 표시    /    단위  건")
    글(48,65,"자료    서울특별시 열린데이터광장 지하철호선별 역별 승하차 인원 정보",9)
    pdf.save()
    return 파일.getvalue()


st.markdown("<div style='color:#0b9488;font-weight:700;letter-spacing:.12em'>서울 지하철　/　2팀</div>", unsafe_allow_html=True)
st.title("요일역 · 약속은 어느 역에서?")

st.write("후보 역을 고르면 평일과 주말의 하루 평균 승하차 건수를 비교해 드려요.")
if st.sidebar.toggle("프로젝트 설명서 보기"):
    try:
        설명 = requests.get("https://raw.githubusercontent.com/kangs123/team02-project/main/README.md",timeout=4)
        설명.raise_for_status()
        내용 = 설명.content.decode("utf-8-sig")
        if "요일역" not in 내용:
            raise ValueError
    except (requests.RequestException, ValueError):
        내용 = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    st.markdown(내용)
    st.stop()
@st.cache_data
def 기본자료():
    표 = pd.read_csv(Path(__file__).with_name("november.csv"))
    표["사용일자"] = pd.to_datetime(표["사용일자"], format="%Y%m%d").dt.date
    표["건수"] = 표["승차총승객수"] + 표["하차총승객수"]
    return 표.pivot(index=["역명","호선명"], columns="사용일자", values="건수")


st.sidebar.header("분석 조건")
방식 = st.sidebar.radio("자료 선택", ["2026년 11월 · 4주", "다른 기간 조회"])
if 방식.startswith("2026"):
    자료 = 기본자료()
    구간 = st.sidebar.selectbox("비교 기간",["4주 전체","1주 · 2~8일","2주 · 9~15일","3주 · 16~22일","4주 · 23~29일"])
    if 구간 != "4주 전체":
        offset = (int(구간[0])-1)*7
        자료 = 자료.iloc[:,offset:offset+7]
    기간 = f"{자료.columns[0]} ~ {자료.columns[-1]}"
else:
    오늘 = date.today()
    with st.sidebar.form("기간"):
        선택 = st.date_input("기준일이 속한 주부터 분석", 오늘 - timedelta(days=14), max_value=오늘)
        주수 = st.radio("분석 기간", [1, 2], format_func=lambda x:f"{x}주", horizontal=True)
        실행 = st.form_submit_button("조회하기", type="primary")
    if 실행 or "설정" not in st.session_state:
        st.session_state.설정 = (선택, 주수)
    선택, 주수 = st.session_state.설정
    시작일 = 선택 - timedelta(days=선택.weekday())
    날짜들 = [시작일 + timedelta(days=i) for i in range(주수*7)]
    기간 = f"{시작일} ~ {날짜들[-1]}"

    if 날짜들[-1] >= 오늘:
        st.warning("전체 기간이 지난 주를 골라 주세요. 2~3주 전 날짜를 권장합니다.")
        st.stop()
    try:
        인증키 = st.secrets["seoulkey"]
    except (KeyError, FileNotFoundError):
        st.error("다른 기간을 조회하려면 Secrets에 seoulkey를 설정해 주세요. 기본 4주 분석은 바로 이용할 수 있습니다.")
        st.stop()
    with st.spinner("서울시 일별 승하차 자료를 확인하는 중입니다."):
        with ThreadPoolExecutor(max_workers=4) as pool:
            응답 = list(pool.map(하루, 날짜들))
    오류 = [f"{d} {r[1]}" for d,r in zip(날짜들,응답) if r[0] is None]
    if 오류:
        st.warning("전체 기간의 자료가 필요합니다. 더 이전 주를 선택하거나 다시 조회해 주세요.")
        st.write(" / ".join(오류))
        if st.button("다시 불러오기"):
            날짜별_조회.clear()
            st.rerun()
        st.stop()
    자료 = pd.concat([r[0] for r in 응답], axis=1, keys=날짜들)
st.caption(f"{기간}　|　평일 {sum(d.weekday()<5 for d in 자료.columns)}일 · 주말 {sum(d.weekday()>=5 for d in 자료.columns)}일")
노선 = st.sidebar.selectbox("호선", ["전체"] + sorted(자료.index.get_level_values(1).unique()))
if 노선 != "전체":
    자료 = 자료.loc[자료.index.get_level_values(1)==노선]
제외 = int(자료.isna().any(axis=1).sum())
자료 = 자료.dropna()
if 자료.empty:
    st.warning("모든 날짜에 집계된 공통 역이 없습니다. 다른 호선이나 기간을 골라 주세요.")
    st.stop()
자료.index = [f"{역} ({선})" for 역,선 in 자료.index]
결과 = 집계(자료)
평일합, 주말합 = 결과["평일"].sum(), 결과["주말"].sum()
a,b,c = st.columns(3)
a.metric("평일 하루 평균",f"{평일합:,.0f}건")
b.metric("주말 하루 평균",f"{주말합:,.0f}건",f"{주말합-평일합:+,.0f}건")
c.metric("비교한 역·호선",f"{len(결과):,}개")
st.caption(f"승차 + 하차 기준  ·  일부 날짜가 빠진 {제외}개 제외  ·  실제 혼잡도는 역 규모와 시간대에 따라 달라집니다.")
강,홍 = "강남 (2호선)","홍대입구 (2호선)"
if 방식.startswith("2026") and {강,홍} <= set(결과.index):
    st.info(f"2호선에서 만난다면? 평일은 홍대입구가 {결과.at[강,'평일']-결과.at[홍,'평일']:,.0f}건, 주말은 강남이 {결과.at[홍,'주말']-결과.at[강,'주말']:,.0f}건 더 적어요. ‘두 역 비교’에서 날짜별로 확인하세요.")
추천탭, 비교탭, 전체탭 = st.tabs(["약속 장소 고르기","두 역 비교","전체 분석과 저장"])
with 추천탭:
    이름 = 결과.index.tolist()
    초기 = [n for n in 이름 if n.split(" (")[0] in ["강남","잠실(송파구청)","홍대입구","신촌","성수"] and n.endswith(" (2호선)")]
    if len(초기)<2:
        초기 = 결과.nlargest(5, "평일").index.tolist()
    후보 = st.multiselect("비교할 역을 검색하거나 선택하세요", 이름, default=초기, key=f"후보{노선}{기간}")
    기준들 = {"주말 이용량 적은 순":"주말","평일 이용량 적은 순":"평일","요일 간 차이 작은 순":"차이 크기"}
    기준 = st.radio("어떤 기준이 중요한가요?", list(기준들),horizontal=True)
    추천 = 결과.loc[후보].sort_index().sort_values(기준들[기준],kind="stable")
    if 후보:
        카드 = st.columns(min(3,len(추천)))
        for i, (역, 행) in enumerate(추천.head(3).iterrows()):
            with 카드[i].container(border=True):
                st.markdown(f"**{i+1}위　{역}**")
                st.subheader(f"{행[기준들[기준]]:,.0f}건")
                st.caption(f"{기준들[기준]} 기준　·　평일 대비 주말 {행['차이']:+,.0f}건")
        if len(추천) > 1:
            차 = 추천.iloc[1][기준들[기준]] - 추천.iloc[0][기준들[기준]]
            st.write(f"1위와 2위의 {기준들[기준]} 기준 차이는 **{차:,.1f}건**입니다.")
        st.bar_chart(추천[["평일","주말"]],stack=False,color=["#24569A","#09867A"])
    else:
        st.info("후보 역을 한 곳 이상 골라 주세요.")
with 비교탭:
    if len(이름)>=2:
        옵션 = list(dict.fromkeys([역 for 역 in ["강남 (2호선)", "홍대입구 (2호선)"] if 역 in 후보] + 후보 + 이름))
        왼쪽,오른쪽 = st.columns(2)
        A = 왼쪽.selectbox("첫 번째 역",옵션)
        B = 오른쪽.selectbox("두 번째 역",[n for n in 옵션 if n!=A])
        추이 = 자료.loc[[A,B]].T
        추이.index = [d.isoformat() for d in 추이.index]
        st.line_chart(추이)
        평일차 = 결과.at[A,"평일"] - 결과.at[B,"평일"]
        주말차 = 결과.at[A,"주말"] - 결과.at[B,"주말"]
        if 평일차 * 주말차 < 0:
            st.info(f"순위가 뒤집힙니다. 평일에는 {A if 평일차 < 0 else B}, 주말에는 {A if 주말차 < 0 else B}의 이용량이 더 적습니다.")
        st.dataframe(결과.loc[[A,B]].round(1))
        st.write(f"두 역의 주말 하루 평균 차이는 {abs(결과.at[A,'주말']-결과.at[B,'주말']):,.0f}건입니다.")
    else:
        st.info("역이 두 곳 이상인 호선을 선택하세요.")
with 전체탭:
    st.write(f"평일보다 주말에 이용량이 늘어난 곳은 {(결과.차이>0).sum()}곳, 줄어든 곳은 {(결과.차이<0).sum()}곳입니다.")
    최상 = 결과["차이 크기"].idxmax()
    st.subheader("평일과 주말의 차이가 큰 역")
    st.write(f"{최상}의 변화 폭이 가장 큽니다. 주말 평균에서 평일 평균을 뺀 값은 {결과.at[최상,'차이']:+,.0f}건입니다.")
    st.bar_chart(결과.nlargest(10,"차이 크기")["차이"],horizontal=True)
    정렬 = 결과.sort_values("차이 크기",ascending=False).rename_axis("역·호선").round(2)
    st.dataframe(정렬)
    st.download_button("집계표 CSV 저장",정렬.to_csv().encode("utf-8-sig"),"요일역_집계.csv","text/csv")
    if 후보:
        st.download_button("선택 결과 PDF 저장",보고서(결과,기간,노선,추천,기준),"요일역_선택결과.pdf","application/pdf")
    else:
        st.info("보고서를 받으려면 약속 장소 탭에서 후보를 선택해 주세요.")
st.caption("인공지능과 디지털 사고 2팀  ·  서울 열린데이터광장 지하철호선별 역별 승하차 인원 정보")
