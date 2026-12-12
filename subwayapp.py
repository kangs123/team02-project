"""기존 Streamlit 실행 경로를 유지한 캠퍼스 생활비 비교 앱."""
from pathlib import Path
from dataclasses import asdict
import pandas as pd
import streamlit as st
from model import Plan, EXAMPLES

st.set_page_config(page_title="공강 한 칸 | 자취할까, 통학할까?",page_icon="🏡",layout="wide")
st.markdown("""<style>
.block-container{max-width:1190px;padding-top:3.7rem}
.banner{background:#162e4d;color:white;padding:24px 30px;border-radius:19px;
background-image:radial-gradient(circle at 92% 120%,#255b68 0 18%,transparent 18.2%),radial-gradient(circle at 92% 120%,#20445e 0 30%,transparent 30.2%)}
.kicker{font-size:13px;font-weight:700;letter-spacing:2px;color:#9bf2ce}
.question{font-weight:800;font-size:clamp(25px,3vw,38px);letter-spacing:-1.5px;line-height:1.4;margin:6px 0}
.subline{font-size:15px;color:#e0eaf2}
[data-testid="stMetric"]{border:1px solid #8794a754;border-radius:14px;padding:12px 16px}
[data-testid="stMetricValue"]{font-size:clamp(18px,2.2vw,29px);font-weight:700}
.answer{padding:18px 22px;background:#e1f6ef;color:#124c45;border-left:5px solid #108471;border-radius:10px;margin:0 0 4px}
.answer strong{font-size:21px}.answer.home{background:#e6efff;color:#18417e;border-color:#416bc2}
.grid{display:grid;grid-template-columns:1.3fr repeat(5,1fr);gap:4px;text-align:center;font-size:clamp(11px,1.2vw,15px)}
.grid span{padding:10px 0;border-radius:6px;align-content:center}
</style>""",unsafe_allow_html=True)
labels=['주당 등교일','수업 주수','월세 납부 개월','본가 편도(분)','자취 편도(분)','본가 편도(원)','자취 편도(원)','월세(원)','월 관리비·공과금(원)','월 추가 생활비(원)','일회성 지출(원)','시간 가치(원/시간)']
def load_example(p):
    st.session_state.update(asdict(p))
if 'days' not in st.session_state:
    load_example(Plan())
def num(key,label,step,low=0,high=10000000):
    return st.number_input(label,min_value=low,max_value=high,step=step,key=key)
with st.sidebar:
    st.header("내 조건 설정")
    st.slider("일주일에 며칠 등교하나요?",1,7,key="days")
    st.slider("본가 → 학교 편도 (분)",0,240,key="home",step=5)
    num("rent","월세 (원)",10000)
    num("value","내 시간 1시간의 가치 (원)",1000,0,100000)
    st.caption("현금만 비교하려면 0원으로 설정하세요.")
    with st.expander("학기와 이동 조건"):
        num("weeks","수업 주수",1,1,52)
        num("months","월세 납부 개월",1,1,24)
        num("room","자취방 → 학교 편도 (분)",5,0,240)
        num("fare","본가 편도 교통비 (원)",100,0,100000)
        num("near","자취 편도 교통비 (원)",100,0,100000)
    with st.expander("관리비와 생활비"):
        num("fees","월 관리비·공과금 (원)",10000)
        num("extra","본가 대비 월 추가 생활비 (원)",10000)
        num("setup","이사 등 일회성 비용 (원)",10000)
    st.button("기본값 복원",on_click=load_example,args=(Plan(),),use_container_width=True)
    st.caption("인공지능과 디지털 사고 · 2팀")
p=Plan(**{k:st.session_state[k] for k in asdict(Plan())})
r=p.result()
def won(v):
    return f"{v:,.0f}원"
def diff(v):
    return "동일" if v==0 else ("자취" if v>0 else "통학")+" "+won(abs(v))+" 유리"
st.markdown("""<div class="banner"><div class="kicker">공강 한 칸　 /　 CAMPUS 02</div>
<div class="question">자취할까, 통학할까?</div><div class="subline">등교일을 하루 줄이면 내 선택도 바뀔까? 한 학기의 돈과 시간을 따져 보세요.</div></div>""",unsafe_allow_html=True)
for col,(name,ex) in zip(st.columns(4),EXAMPLES.items()):
    col.button(name,on_click=load_example,args=(ex,),use_container_width=True)
st.caption(f"예시 버튼은 모든 설정을 바꿉니다. 왼쪽 설정에서 직접 수정하세요.　주 {p.days}일 × {p.weeks}주　·　월세 {p.months}개월　·　시간당 {won(p.value)}")
delta=r['delta']
hours=r['minutes']/60
money="현금 지출은 같아요." if not delta else f"{'통학' if delta>0 else '자취'}하면 현금 {won(abs(delta))}을 아껴요."
time="두 곳의 이동 시간은 같아요." if not hours else f"{'자취' if hours>0 else '통학'}하면 {abs(hours):,.1f}시간을 아껴요."
st.markdown(f"""<div class="answer {'home' if r['gain']<0 else ''}"><strong>시간까지 고려하면　{diff(r['gain'])}</strong><br>{money} {time}</div>""",unsafe_allow_html=True)
a,b,c=st.columns(3)
a.metric("통학 지출",won(r['home_cost']))
b.metric("자취 지출",won(r['room_cost']))
c.metric("두 선택이 같아지는 월세",won(r['limit']) if r['limit']>=0 else "0원도 통학 유리")
tab,sim,detail,help_tab=st.tabs(["내 선택","등교일 × 월세","계산서 저장","프로젝트 설명서"])
with tab:
    st.subheader("수업을 하루로 더 모은다면?")
    if p.days>1:
        less=p.scenario(days=p.days-1)
        st.write(f"주 {p.days-1}일이면 **{diff(less['gain'])}**. 자취로 아낄 수 있는 시간은 주 {p.days}일보다 {(r['minutes']-less['minutes'])/60:,.1f}시간 줄어요." if hours>0 else f"주 {p.days-1}일이면 **{diff(less['gain'])}**.")
    else:
        st.write(f"이미 주 1일이에요. 주 2일이면 **{diff(p.scenario(days=2)['gain'])}**.")
    if r['limit']<0:
        st.info("월세가 0원이어도 다른 비용과 이동 시간을 합치면 통학이 유리해요.")
    else:
        st.info(f"다른 조건이 같다면 월세가 약 {won(r['limit'])}보다 낮을 때 자취가 유리해요. 현재 월세는 {won(p.rent)}이에요.")
    if hours>0 and delta>=0:
        st.write(f"자취로 이동 시간 1시간을 줄이는 데 드는 추가 지출은 **{won(delta/hours)}**이에요. 내가 정한 시간 가치와 비교해 보세요.")
    st.caption("시간 가치는 실제 수입이 아닙니다. 돈으로 환산해 보는 개인의 기준입니다.")
    for label,amount,color in [('본가 통학',r['home_cost'],'#4272c2'),('학교 근처 자취',r['room_cost'],'#108471')]:
        width=100*amount/max(1,r['home_cost'],r['room_cost'])
        st.markdown(f'<div>{label}　<b>{won(amount)}</b></div><div style="background:#8997ab30;border-radius:8px"><div style="width:{width}%;background:{color};height:14px;border-radius:8px"></div></div>',unsafe_allow_html=True)
with sim:
    st.subheader("어떤 조건에서 선택이 바뀔까?")
    st.write("칸마다 시간까지 고려해 유리한 쪽과 차액을 표시해요. 단위는 만 원입니다.")
    start=max(0,p.rent-100000)
    rents=[start+50000*i for i in range(5)] if p.rent>=100000 else sorted(set([p.rent,0,50000,100000,150000,200000]))[:5]
    cells='<span>월세 ↓</span>'+''.join(f'<span>주 {i}일</span>' for i in range(1,6))
    for rent in rents:
        cells+=f'<span>{rent/10000:g}만</span>'
        for day in range(1,6):
            x=p.scenario(days=day,rent=rent)
            bg='#c8f0e1' if x['gain']>0 else '#dbe8ff' if x['gain']<0 else '#eee'
            border='outline:2px solid #ed882b;' if (day,rent)==(p.days,p.rent) else ''
            cells+=f"""<span style="background:{bg};color:#19324c;{border}">{x['winner']}<br>{abs(x['gain'])/10000:,.1f}</span>"""
    st.markdown('<div class="grid">'+cells+'</div>',unsafe_allow_html=True)
    st.caption("주 1~5일 비교 · 현재 조건은 주황 테두리로 표시합니다. 주 6~7일은 아래 표에서 확인하세요.")
    rows=[]
    for day in range(1,8):
        x=p.scenario(days=day)
        rows.append([day,x['winner'],round(x['gain']),round(x['limit']) if x['limit']>=0 else None])
    st.dataframe(pd.DataFrame(rows,columns=['주당 등교일','유리한 쪽','자취 이점(원)','균형 월세(원)']),hide_index=True)
    st.caption("자취 이점이 음수이면 통학이 유리하며, 균형 월세가 비어 있으면 월세 0원에서도 통학이 유리합니다.")
with detail:
    n=p.days*p.weeks*2
    chart=pd.DataFrame([['교통비',n*p.fare,n*p.near],['월세',0,p.months*p.rent],['관리비·공과금',0,p.months*p.fees],['추가 생활비',0,p.months*p.extra],['이사 등',0,p.setup],['지출 합계',r['home_cost'],r['room_cost']],['이동 시간 환산액',n*p.home*p.value/60,n*p.room*p.value/60],['총 비교값',r['home_cost']+n*p.home*p.value/60,r['room_cost']+n*p.room*p.value/60]],columns=['항목','통학','자취'])
    st.dataframe(chart.style.format({'통학':'{:,.0f}원','자취':'{:,.0f}원'}),hide_index=True)
    st.caption("본가와 자취에서 똑같이 드는 지출은 제외했습니다. 시간 환산액은 현금 합계에 포함되지 않습니다.")
    csv=chart.to_csv(index=False)+'\n'+pd.DataFrame({'설정':labels,'입력값':list(asdict(p).values())}).to_csv(index=False)
    st.download_button("내 조건과 계산서 저장 · CSV",csv.encode('utf-8-sig'),'캠퍼스_계산서.csv','text/csv')
with help_tab:
    st.markdown(Path(__file__).with_name("README.md").read_text(encoding='utf-8'))
st.caption("부산 도시철도 어른 카드 운임과 2026년 최저임금을 예시 기준으로 사용했습니다. 월세·생활비·시간표는 가정값입니다.")
