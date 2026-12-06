import requests
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from datetime import datetime

인증키 = st.secrets["seoulkey"]

st.set_page_config(layout="wide")

st.markdown("""
<style>
    .block-container {
        padding-top: 1rem;
    }
    [data-testid="stSidebar"] {
        background-color: #eef5fc;
    }
</style>
""", unsafe_allow_html=True)

st.sidebar.header("사용일자 선택")
사용일자 = st.sidebar.date_input("사용일자를 선택하세요")
date = 사용일자.strftime("%Y%m%d")

st.markdown(
    "<h1 style='text-align:center; color:#17365d;'>서울시 지하철 승하차 인원 분석</h1>",
    unsafe_allow_html=True
)

with st.expander("프로젝트 설명서"):
    st.write("서울시 지하철 승하차 인원 데이터를 API를 통해 수집합니다.")
    st.write("선택한 날짜의 지하철 이용객 수와 주요 통계 정보를 분석합니다.")
    st.write("총승객수 상위 10개 역의 승하차 인원을 그래프로 시각화합니다.")
    st.error("README.md 파일에서 더 자세한 프로젝트 설명을 볼 수 있습니다. (우측 상단의 GitHub 아이콘 클릭)")

st.markdown("---")

st.markdown(f"**선택한 사용일자 : {사용일자.strftime('%Y년 %m월 %d일')}**")

all_data = []
start = 1

try:
    while True:
        end = start + 999

        url = f"http://openapi.seoul.go.kr:8088/{인증키}/json/CardSubwayStatsNew/{start}/{end}/{date}"

        response = requests.get(url, timeout=20)
        response.raise_for_status()
        data = response.json()

        if "CardSubwayStatsNew" not in data:
            break

        result = data["CardSubwayStatsNew"]
        rows = result.get("row", [])
        total = result.get("list_total_count", 0)

        all_data.extend(rows)

        if not rows or len(all_data) >= total:
            break

        start += 1000

    if len(all_data) == 0:
        st.warning("해당 날짜의 데이터가 없습니다. 다시 선택하세요.")
        st.stop()

except (requests.RequestException, ValueError):
    st.error("데이터를 가져오는 중 오류가 발생했습니다.")
    st.stop()

subway = pd.DataFrame(all_data)

subway = subway[[
    "USE_YMD",
    "SBWY_ROUT_LN_NM",
    "SBWY_STNS_NM",
    "GTON_TNOPE",
    "GTOFF_TNOPE"
]]

subway.columns = [
    "사용일자",
    "호선명",
    "역명",
    "승차총승객수",
    "하차총승객수"
]

subway["승차총승객수"] = pd.to_numeric(
    subway["승차총승객수"], errors="coerce"
)

subway["하차총승객수"] = pd.to_numeric(
    subway["하차총승객수"], errors="coerce"
)

subway["총승객수"] = (
    subway["승차총승객수"] + subway["하차총승객수"]
)

st.subheader("데이터 기본 정보")

col1, col2, col3 = st.columns(3)

col1.metric("총 수집된 역/노선 수", f"{len(subway):,}개")
col2.metric("결측치", f"{subway.isna().sum().sum():,}개")
col3.metric("중복 행", f"{subway.duplicated().sum():,}개")

st.markdown("---")

st.subheader("총승객수 통계 요약")

col1, col2, col3 = st.columns(3)

col1.metric("최대 총승객수", f"{subway['총승객수'].max():,.0f}명")
col2.metric("최소 총승객수", f"{subway['총승객수'].min():,.0f}명")
col3.metric("평균 총승객수", f"{subway['총승객수'].mean():,.0f}명")

st.markdown("---")

station = subway.groupby("역명")["총승객수"].sum()
top3 = station.sort_values(ascending=False).head(3)

st.subheader("역명별 총승객수 상위 3개")

colors = ["#D4A017", "#8492A6", "#B87333"]

for i, (name, count) in enumerate(top3.items(), 1):
    st.markdown(
        f"<h4 style='color:{colors[i-1]};'>{i}위. {name} : {count:,.0f}명</h4>",
        unsafe_allow_html=True
    )
    st.progress(float(count / top3.max()) if top3.max() > 0 else 0.0)

st.markdown("---")

top10 = subway.groupby(
    ["역명", "호선명"]
)[["승차총승객수", "하차총승객수"]].sum()

top10["총승객수"] = (
    top10["승차총승객수"] + top10["하차총승객수"]
)

top10 = top10.sort_values(
    "총승객수", ascending=False
).head(10)

top10 = top10.reset_index()

top10["역명(호선명)"] = (
    top10["역명"] + "(" + top10["호선명"] + ")"
)

st.subheader("총승객수 상위 10개")

table = top10[["역명(호선명)", "총승객수"]].copy()
table.insert(0, "순위", range(1, len(table) + 1))

st.dataframe(
    table.style.format({"총승객수": "{:,.0f}"}),
    hide_index=True,
    use_container_width=True
)

st.markdown("---")

st.subheader("지하철 승하차 인원 분석 그래프")

plt.rcParams["font.family"] = "NanumGothic"
plt.rcParams["axes.unicode_minus"] = False

fig, ax1 = plt.subplots(figsize=(15, 8))

x = range(len(top10))

bar = ax1.bar(
    x,
    top10["총승객수"],
    width=0.8,
    color="skyblue",
    label="총승객수"
)

ax1.set_ylabel("총승객수")
ax1.set_ylim(0, max(1, top10["총승객수"].max() * 1.2))
ax1.yaxis.grid(True, linestyle="--", alpha=0.3)
ax1.set_axisbelow(True)

for rect, count in zip(bar, top10["총승객수"]):
    ax1.text(
        rect.get_x() + rect.get_width() / 2,
        rect.get_height(),
        f"{count:,.0f}",
        ha="center",
        va="bottom",
        fontsize=9
    )

ax2 = ax1.twinx()

line1, = ax2.plot(
    x,
    top10["승차총승객수"],
    marker="o",
    color="red",
    label="승차총승객수"
)

line2, = ax2.plot(
    x,
    top10["하차총승객수"],
    marker="s",
    color="green",
    label="하차총승객수"
)

ax2.set_ylabel("승하차 승객수")
ax2.set_ylim(0, 140000)
ax2.set_yticks(range(0, 140001, 20000))

ax1.legend(
    [bar, line1, line2],
    ["총승객수", "승차총승객수", "하차총승객수"],
    loc="upper right"
)

ax1.set_xticks(list(x))
ax1.set_xticklabels(
    top10["역명(호선명)"],
    rotation=45,
    ha="right"
)

date_title = datetime.strptime(
    date, "%Y%m%d"
).strftime("%Y년 %m월 %d일")

plt.title(
    f"[{date_title}] 지하철 역명(호선명) 기준 승하차 인원 상위 10개 항목"
)

plt.tight_layout()
st.pyplot(fig)
plt.close(fig)

st.markdown("---")

st.caption("데이터 출처 : 서울특별시 열린데이터광장")