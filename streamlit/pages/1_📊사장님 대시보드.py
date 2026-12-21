"""
마케팅 대시보드 페이지
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "agent"))  # 에이전트 코드(저장소 루트의 agent/)
import data_store
import store_metrics as sm  # 계산은 모두 여기(agent/store_metrics.py). 이 파일은 그림과 화면만 맡는다

@st.cache_data(ttl=3600)  # 1시간 캐싱
def load_data():
    """데이터 로드 (캐싱 최적화)"""
    try:
        flow_df = data_store.load('유동인구')
        # shortcut: 임대료.csv가 빈 파일이고 화면에서 안 쓰여 빈 DF로 둠, 임대료 데이터 확보 시 data_store.load('임대료')로 교체
        rent_df = pd.DataFrame()
        integrated_df = data_store.load('통합_제공데이터')

        # 기준일ID를 날짜로 변환
        if '기준일ID' in flow_df.columns:
            flow_df['기준일자'] = pd.to_datetime(flow_df['기준일ID'].astype(str), format='%Y%m%d', errors='coerce')

        # 기준년월을 날짜로 변환 (다양한 형식 지원)
        if '기준년월' in integrated_df.columns:
            # ISO8601 형식도 지원 (YYYY-MM-DD, YYYY-MM 등)
            integrated_df['기준년월'] = pd.to_datetime(integrated_df['기준년월'], format='ISO8601', errors='coerce')

        return flow_df, rent_df, integrated_df
    except Exception as e:
        st.error(f"데이터 로드 실패: {e}")
        return None, None, None


# 아래 create_* 는 store_metrics 의 계산 결과로 Plotly 그림만 만든다. 점수 식이나 집계는 여기에 두지 않는다.
GRADE_STYLE = {'우수': ("#78FB71", "#E8FDE8", "🏆"), '양호': ("#66B0FF", "#E3F2FD", "✅"), '개선 필요': ("#FF6B6B", "#FFE8E8", "⚠️")}
RANK_COLOR = {'우수': "#78FB71", '보통': "#FFA172", '개선 필요': "#FF7E7E"}  # 소프트 그린, 오렌지, 핑크


def get_store_district_code(store_info, flow_df):
    return sm.district_codes(store_info, flow_df)


def create_business_strength_radar(df, store_id):
    """비즈니스 강점 분석 레이더 차트 + 상세 인사이트"""
    m = sm.strength(df, store_id)
    if m is None:
        return None, None, None
    categories, store_values, avg_values = m['categories'], m['store_values'], m['avg_values']
    overall_score, avg_score, grade, comment = m['score'], m['avg_score'], m['grade'], m['comment']
    cut_top, cut_mid = m['cuts']
    GRADE_TOP_PCT, GRADE_BOTTOM_PCT = sm.GRADE_TOP_PCT, sm.GRADE_BOTTOM_PCT
    grade_color, grade_bg, grade_emoji = GRADE_STYLE[grade]
    metric_explanations = m['explanations']

    summary = f"""
    <div style="padding: 20px; border-radius: 12px; background-color: #f8f9fa; margin-bottom: 20px; border-left: 5px solid {grade_color};">
        <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;">
        <div style="flex: 1; min-width: 200px;">
            <h5 style="margin: 0; display: inline;">📊 종합 평가 : 
            <div style="display: inline-block; padding: 8px 16px; border-radius: 8px; background-color: {grade_bg};">
                <span style="font-size: 18px; font-weight: bold; color: {grade_color};">{grade_emoji} {grade}</span>
            </div> </h5>
        </div>
            <div style="flex: 2; min-width: 300px; display: flex; gap: 30px; align-items: center;">
                <div>
                    <strong>종합 점수</strong>: <span style="font-size: 18px; font-weight: bold; color: {grade_color};">{overall_score:.1f}점</span> / 100점
                </div>
                <div>
                    <strong>전체 평균</strong>: {avg_score:.1f}점
                </div>
                <div>
                    <strong>등급 기준</strong>: 상위 {GRADE_TOP_PCT}%({cut_top:.1f}점 이상) 우수, 하위 {GRADE_BOTTOM_PCT}%({cut_mid:.1f}점 미만) 개선 필요
                </div>
                <div>
                    <strong>평균 대비</strong>: <span style="color: {'#2ca02c' if overall_score >= avg_score else '#d62728'}; font-weight: bold; font-size: 16px;">{overall_score - avg_score:+.1f}점</span>
                </div>
            </div>
        </div>
        <p style="margin: 15px 0 0 0; color: #555; border-top: 1px solid #ddd; padding-top: 10px;">
            💡 {comment}
        </p>
    """

    # Plotly 레이더 차트
    fig = go.Figure()
    
    # 평균선
    fig.add_trace(go.Scatterpolar(
        r=avg_values + [avg_values[0]],
        theta=categories + [categories[0]],
        fill='toself',
        name='전체 평균',
        line=dict(color='lightgray', width=2),
        fillcolor='rgba(200, 200, 200, 0.2)',
        hovertemplate='<b>%{theta}</b><br>평균: %{r:.1f}점<extra></extra>'
    ))
    
    # 가맹점 데이터
    fig.add_trace(go.Scatterpolar(
        r=store_values + [store_values[0]],
        theta=categories + [categories[0]],
        fill='toself',
        name='현재 매장',
        line=dict(color='#66B0FF', width=3),
        fillcolor='rgba(102, 176, 255, 0.3)',
        hovertemplate='<b>%{theta}</b><br>점수: %{r:.1f}점<extra></extra>'
    ))
    
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                showticklabels=True,
                tickfont=dict(size=10),
                tickmode='linear',
                tick0=0,
                dtick=20
            ),
            angularaxis=dict(
                tickfont=dict(size=11)
            )
        ),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.15,
            xanchor="center",
            x=0.5
        ),
        title=f'<b>비즈니스 강점 분석</b><br><sub>종합 점수: {overall_score:.1f}점 ({grade})</sub>',
        height=450,
        margin=dict(t=100, b=80, l=80, r=80)
    )
    
    return fig, summary, metric_explanations


def create_sales_trend_comparison(df, store_id):
    """매출 추이 비교 레이더 차트 (업종/상권 평균 비교)"""
    m = sm.detail(df, store_id)
    if m is None:
        return None, None, None, None
    comparison_label = m['comparison_label']

    def create_single_radar(title, subtext, series):
        mean_vals, store_vals = (np.array(s['r'][:-1]) for s in series)
        labels = series[0]['theta'][:-1]

        fig = go.Figure()
        
        # 평균선
        fig.add_trace(go.Scatterpolar(
            r=mean_vals.tolist() + [mean_vals[0]],
            theta=labels + [labels[0]],
            fill='toself',
            name=comparison_label,
            line=dict(color='lightgray', width=2),
            fillcolor='rgba(200, 200, 200, 0.25)',
            hovertemplate='<b>%{theta}</b><br>' + comparison_label + ': %{r:.1f}<extra></extra>'
        ))
        
        # 가맹점 데이터
        fig.add_trace(go.Scatterpolar(
            r=store_vals.tolist() + [store_vals[0]],
            theta=labels + [labels[0]],
            fill='toself',
            name=f'현재 매장',
            line=dict(color='#66B0FF', width=3),
            fillcolor='rgba(102, 176, 255, 0.3)',
            hovertemplate='<b>%{theta}</b><br>우리 매장: %{r:.1f}<extra></extra>'
        ))
        
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    showticklabels=True,
                    tickfont=dict(size=9)
                ),
                angularaxis=dict(
                    tickfont=dict(size=10)
                )
            ),
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=-0.2,
                xanchor="center",
                x=0.5
            ),
            title=f'<b>{title}</b><br><sub>{subtext}</sub>',
            height=400,
            margin=dict(t=80, b=60, l=60, r=60)
        )
        
        return fig

    charts = [(title, create_single_radar(title, subtext, series)) for title, subtext, series in m['charts']]
    return charts, m['insight_text'], comparison_label, m['interpretation']


def create_customer_segment_pie(df, store_id):
    """고객 세그먼트 파이 차트 (남녀 비중 툴팁 추가)"""
    series = sm.customer_age(df, store_id)
    if series is None:
        return None
    s = series[0]

    hover_texts = []
    for age, total, male, female in zip(s['labels'], s['values'], s['male'], s['female']):
        male_pct = (male / total * 100) if total > 0 else 0
        female_pct = (female / total * 100) if total > 0 else 0
        hover_texts.append(f"<b>{age}</b><br>"
                           f"전체: {total:.1f}%<br>"
                           f"남성: {male:.1f}% ({male_pct:.0f}%)<br>"
                           f"여성: {female:.1f}% ({female_pct:.0f}%)")

    fig = go.Figure(data=[go.Pie(
        labels=s['labels'],
        values=s['values'],
        hole=0.4,
        marker=dict(colors=['#ff9999', '#66b3ff', '#99ff99', '#ffcc99', '#ff99cc']),
        textinfo='label+percent',
        textfont_size=12,
        hovertext=hover_texts,
        hoverinfo='text'
    )])

    fig.update_layout(
        title='<b>고객 연령대 분포</b>',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40),
        showlegend=False
    )

    return fig


def create_customer_type_pie(df, store_id):
    """고객 유형 파이 차트 + 인사이트"""
    m = sm.customer_type(df, store_id)
    if m is None:
        return None, None
    s, max_type, max_value = m['series'][0], m['max_type'], m['max_value']

    fig = go.Figure(data=[go.Pie(
        labels=s['labels'],
        values=s['values'],
        marker=dict(colors=["#78FB71", "#66B0FF", "#FFA172"]),
        hole=0.4,  # 도넛 차트
        textinfo='label+percent',
        textfont=dict(size=13),
        hovertemplate='<b>%{label}</b><br>비율: %{value:.1f}%<br>(%{percent})<extra></extra>'
    )])

    fig.update_layout(
        title='<b>고객 유형별 구성</b>',
        height=350,
        margin=dict(t=40, b=40, l=20, r=20),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.15,
            xanchor="center",
            x=0.5
        ),
        annotations=[dict(
            text=f'<b>{max_type}</b><br>{max_value:.1f}%',
            x=0.5, y=0.5,
            font_size=14,
            showarrow=False
        )]
    )

    return fig, m['insight_text']


def create_retention_chart(df, store_id):
    """재방문/신규 고객 추이 (전월 대비 변화율 포함)"""
    series = sm.retention(df, store_id)
    if series is None:
        return None

    fig = go.Figure()
    for s, label, color in zip(series[:2], ('재방문 고객', '신규 고객'), ('#2ca02c', '#ff7f0e')):
        fig.add_trace(go.Scatter(
            x=s['x'],
            y=s['y'],
            mode='lines+markers',
            name=s['name'],
            line=dict(color=color, width=3),
            marker=dict(size=7),
            customdata=[[d] for d in s['diff']],
            hovertemplate=f'<b>{label}</b><br>' +
                          '%{x|%Y-%m}<br>' +
                          '비중: %{y:.1f}%<br>' +
                          '전월 대비: %{customdata[0]:+.1f}%p<br>' +
                          '<extra></extra>'
        ))

    # 최근 달 강조
    for s, color in zip(series[2:], ('#2ca02c', '#ff7f0e')):
        fig.add_trace(go.Scatter(
            x=s['x'],
            y=s['y'],
            mode='markers',
            name=s['name'],
            marker=dict(size=12, color=color, symbol='star'),
            showlegend=False,
            hoverinfo='skip'
        ))

    fig.update_layout(
        title='<b>재방문/신규 고객 비중</b>',
        xaxis_title='기준년월',
        yaxis_title='비중 (%)',
        hovermode='x unified',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )

    return fig


def create_flow_analysis_dashboard(flow_df, district_code, store_info):
    """유동인구 종합 분석 대시보드: 시간대별 합계, 나이대 분포, 성별"""
    m = sm.flow(flow_df, district_code)
    if m is None:
        return None, None, None

    # 1. 시간대별 총 유동인구 + 피크타임 강조
    t = m['time'][0]
    fig1 = go.Figure()
    fig1.add_trace(go.Bar(
        x=t['x'],
        y=t['y'],
        marker_color=['#ff7f0e' if peak else '#1f77b4' for peak in t['is_peak']],
        text=[f'{v:,.0f}' for v in t['y']],
        textposition='outside',
        textfont=dict(size=11),
        hovertemplate='<b>시간대 %{x}</b><br>' +
                      '평균 유동인구: %{y:,.0f}명<br>' +
                      '<extra></extra>'
    ))
    fig1.add_hline(
        y=t['avg'],
        line_dash="dash",
        line_color="gray",
        annotation_text=f"평균: {t['avg']:,.0f}명",
        annotation_position="right"
    )
    fig1.update_layout(
        title='<b>시간대별 평균 유동인구 (오렌지: 피크타임)</b>',
        xaxis_title='시간대',
        yaxis_title='평균 유동인구 (명)',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40)
    )

    # 2. 시간대별 연령대 분포
    fig2 = go.Figure()
    for s in m['age']:
        fig2.add_trace(go.Scatter(
            x=s['x'],
            y=s['y'],
            mode='lines',
            name=s['name'],
            line=dict(width=2.5),
            stackgroup='one',
            hovertemplate='<b>%{fullData.name}</b><br>' +
                         '시간대: %{x}<br>' +
                         '인구수: %{y:,.0f}명<br>' +
                         '<extra></extra>'
        ))
    fig2.update_layout(
        title='<b>시간대별 연령대 유동인구 분포</b>',
        xaxis_title='시간대',
        yaxis_title='유동인구 (명)',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40),
        hovermode='x unified',
        legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5)
    )

    # 3. 시간대별 성별
    fig3 = go.Figure()
    for s, color in zip(m['gender'], ('#4169E1', '#FF69B4')):
        fig3.add_trace(go.Bar(
            x=s['x'],
            y=s['y'],
            name=s['name'],
            marker_color=color,
            hovertemplate=f"<b>{s['name']}</b><br>" +
                         '시간대: %{x}<br>' +
                         '인구수: %{y:,.0f}명<br>' +
                         '비율: %{customdata:.1f}%<br>' +
                         '<extra></extra>',
            customdata=s['ratio']
        ))
    fig3.update_layout(
        title='<b>시간대별 성별 유동인구</b>',
        xaxis_title='시간대',
        yaxis_title='유동인구 (명)',
        barmode='stack',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )

    return fig1, fig2, fig3


def analyze_flow_insights(flow_df, district_code, store_info):
    return sm.flow_insights(flow_df, district_code)


def create_delivery_ratio_chart(df, store_id):
    """배달매출 비율 추이 (전월 대비 변화율 포함)"""
    store_data = df[df['가맹점구분번호'] == store_id].copy()
    
    if store_data.empty:
        return None
    
    store_data = store_data.sort_values('기준년월')
    
    # 전월 대비 변화율 계산
    store_data['배달_변화'] = store_data['배달매출금액 비율'].diff()
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=store_data['기준년월'],
        y=store_data['배달매출금액 비율'],
        mode='lines+markers',
        name='배달매출 비율',
        line=dict(color='#9467bd', width=3),
        marker=dict(size=7),
        fill='tozeroy',
        fillcolor='rgba(148, 103, 189, 0.3)',
        customdata=store_data[['배달_변화']],
        hovertemplate='<b>%{x|%Y-%m}</b><br>' +
                      '배달 비율: %{y:.1f}%<br>' +
                      '전월 대비: %{customdata[0]:+.1f}%p<br>' +
                      '<extra></extra>'
    ))
    
    # 최근 달 강조
    if len(store_data) > 0:
        last_point = store_data.iloc[-1]
        fig.add_trace(go.Scatter(
            x=[last_point['기준년월']],
            y=[last_point['배달매출금액 비율']],
            mode='markers',
            name='최근 데이터',
            marker=dict(size=15, color='#ff7f0e', symbol='star'),
            showlegend=False,
            hoverinfo='skip'
        ))
    
    fig.update_layout(
        title='<b>배달매출 비율 추이</b>',
        xaxis_title='기준년월',
        yaxis_title='비율 (%)',
        hovermode='x unified',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40)
    )
    
    return fig


def create_competitive_position(df, store_id):
    """경쟁 포지션 분석 (직관적인 바 차트 + 해석)"""
    m = sm.compete(df, store_id)
    if m is None:
        return None, None
    me, avg = m['series']
    categories, values = me['x'], me['y']
    avg_industry, avg_area = avg['y']
    eval_industry, eval_area = m['evals']  # (평가, 설명)

    fig = go.Figure()

    # 가맹점 순위 바
    fig.add_trace(go.Bar(
        x=categories,
        y=values,
        name=me['name'],
        marker=dict(color=[RANK_COLOR[eval_industry[0]], RANK_COLOR[eval_area[0]]], line=dict(color='white', width=2)),
        text=[f'{v:.1f}%<br>({e[0]})' for v, e in zip(values, m['evals'])],
        textposition='outside',
        textfont=dict(size=12, color='black'),
        hovertemplate=(
            '<b>%{x}</b><br>'
            '순위 비율: %{y:.1f}%<br>'
            '<b>해석:</b> %{customdata[0]}<br>'
            '평균 대비: %{customdata[1]}<br>'
            '<extra></extra>'
        ),
        customdata=[
            [eval_industry[1], f'{values[0] - avg_industry:+.1f}%p'],
            [eval_area[1], f'{values[1] - avg_area:+.1f}%p']
        ]
    ))

    # 평균선 (반투명 바)
    fig.add_trace(go.Bar(
        x=categories,
        y=[avg_industry, avg_area],
        name=avg['name'],
        marker=dict(color='lightgray', opacity=0.5, line=dict(color='gray', width=1)),
        text=[f'평균: {avg_industry:.1f}%', f'평균: {avg_area:.1f}%'],
        textposition='inside',
        hovertemplate='<b>전체 평균</b><br>%{y:.1f}%<extra></extra>'
    ))

    # 기준선
    fig.add_hline(
        y=50,
        line_dash="dash",
        line_color="rgba(255,0,0,0.3)",
        annotation_text="중위값 (50%)",
        annotation_position="right",
        annotation_font=dict(size=10, color="red")
    )

    fig.update_layout(
        title='<b>경쟁 포지션 분석</b><br><sub>※ 순위 비율이 낮을수록 경쟁력이 우수함</sub>',
        xaxis_title='',
        yaxis_title='순위 비율 (%)',
        yaxis_range=[0, 100],
        height=350,
        margin=dict(t=60, b=40, l=40, r=40),
        showlegend=True,
        legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5),
        barmode='group'
    )

    return fig, m['interpretation']


def create_gender_comparison(df, store_id):
    """성별 고객 비교"""
    series = sm.customer_gender(df, store_id)
    if series is None:
        return None

    fig = go.Figure(data=[go.Pie(
        labels=series[0]['labels'],
        values=series[0]['values'],
        hole=0.5,
        marker=dict(colors=['#4169E1', '#FF69B4']),
        textinfo='label+percent',
        textfont_size=14
    )])

    fig.update_layout(
        title='<b>성별 고객 비율</b>',
        height=350,
        margin=dict(t=40, b=40, l=40, r=40),
        showlegend=False
    )

    return fig


def main():
    st.set_page_config(
        page_title="마케팅 대시보드",
        page_icon="📊",
        layout="wide"
    )
    
    # 데이터 로드
    with st.spinner('데이터 로딩 중...'):
        flow_df, rent_df, integrated_df = load_data()
    
    if integrated_df is None:
        st.error("❌ 데이터를 불러올 수 없습니다. CSV 파일 경로를 확인하세요.")
        return
    
    # 헤더
    st.markdown("""
        <h1 style='text-align: center; color: #1f77b4;'>📊 마케팅 대시보드</h1>
        <p style='text-align: center; color: #666; font-size: 18px;'>가맹점 데이터 기반 종합 분석 시스템</p>
    """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # 가맹점 및 분석 기간 설정
    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        # 가맹점 선택
        available_stores = integrated_df['가맹점구분번호'].dropna().unique()

        if len(available_stores) == 0:
            st.error("❌ 유효한 가맹점 데이터가 없습니다.")
            return

        # 🚀 가맹점 정보 매핑 생성 - 대폭 최적화
        # groupby만 사용 (불필요한 isin 필터링 제거)
        store_info_df = integrated_df.groupby('가맹점구분번호')[['가맹점명', '업종', '상권']].first()

        # 벡터화된 문자열 포맷팅 (반복문 제거)
        store_info_df['display'] = (
            store_info_df['가맹점명'].fillna('알 수 없음') + ' (' +
            store_info_df['업종'].fillna('일반') + ') - ' +
            store_info_df['상권'].fillna('미분류')
        )

        # 매핑 딕셔너리 생성 (O(1) 조회를 위해)
        store_display_map = store_info_df['display'].to_dict()
        display_to_store_map = {v: k for k, v in store_display_map.items()}  # 역방향 매핑

        # 표시용 리스트 (available_stores 순서 유지)
        store_options = [store_display_map.get(store_id, str(store_id)) for store_id in available_stores]

        selected_display = st.selectbox(
            "🏪 가맹점",
            options=store_options,
            index=0,
            help="분석할 가맹점과 분석기간을 선택하세요"
        )

        # 선택된 표시명에서 실제 가맹점 ID 역추출 (O(1) 조회)
        selected_store = display_to_store_map.get(selected_display)
        
        # 분석 기간 선택
        available_months = sorted(integrated_df['기준년월'].dropna().unique())
        
        if len(available_months) > 0:
            # 포맷 변환 함수
            def format_month(x):
                if isinstance(x, pd.Timestamp):
                    return x.strftime('%Y-%m')
                else:
                    x_str = str(int(x))
                    return f"{x_str[:4]}-{x_str[4:]}"
            
            date_col1, date_col2 = st.columns(2)
            
            with date_col1:
                start_month = st.selectbox(
                    "📅 시작 월",
                    options=available_months,
                    index=0,  # 전체 기간의 첫 달을 디폴트로
                    format_func=format_month
                )
            
            with date_col2:
                end_month = st.selectbox(
                    "📅 종료 월",
                    options=available_months,
                    index=len(available_months) - 1,  # 전체 기간의 마지막 달을 디폴트로
                    format_func=format_month
                )
            
            # 선택된 기간으로 데이터 필터링
            integrated_df = integrated_df[
                (integrated_df['기준년월'] >= start_month) &
                (integrated_df['기준년월'] <= end_month)
            ]
            
            st.info(f"📊 분석 기간: {format_month(start_month)} ~ {format_month(end_month)} ({len(integrated_df):,}건)")
        else:
            st.warning("날짜 데이터가 없습니다.")

    if not selected_store:
        st.warning("⚠️ 가맹점을 선택하세요.")
        return

    # 선택된 가맹점 데이터
    store_data = integrated_df[integrated_df['가맹점구분번호'] == selected_store]

    if store_data.empty:
        st.error(f"❌ 선택한 가맹점의 선택된 기간 데이터가 없습니다.")
        return

    store_info = store_data.iloc[0]
    store_data_sorted = store_data.sort_values('기준년월')
    recent_data = store_data_sorted.iloc[-1]

    # 전월 데이터 (있는 경우)
    prev_data = store_data_sorted.iloc[-2] if len(store_data_sorted) >= 2 else None


    st.markdown("---")
    
    # 가맹점 정보 헤더
    info_col1, info_col2, info_col3, info_col4 = st.columns(4)
    
    with info_col1:
        st.markdown(f"""
            <div style='background-color: #f0f8ff; padding: 15px; border-radius: 10px; border-left: 5px solid #1f77b4;'>
                <h4 style='margin: 0; color: #1f77b4;'>📍 가맹점명</h4>
                <p style='margin: 5px 0 0 0; font-size: 16px;'>{store_info.get('가맹점명', 'N/A')}</p>
            </div>
        """, unsafe_allow_html=True)
    
    with info_col2:
        st.markdown(f"""
            <div style='background-color: #f0fff0; padding: 15px; border-radius: 10px; border-left: 5px solid #2ca02c;'>
                <h4 style='margin: 0; color: #2ca02c;'>🏢 업종</h4>
                <p style='margin: 5px 0 0 0; font-size: 16px;'>{store_info.get('업종', 'N/A')}</p>
            </div>
        """, unsafe_allow_html=True)
    
    with info_col3:
        st.markdown(f"""
            <div style='background-color: #fff5ee; padding: 15px; border-radius: 10px; border-left: 5px solid #ff7f0e;'>
                <h4 style='margin: 0; color: #ff7f0e;'>📍 상권</h4>
                <p style='margin: 5px 0 0 0; font-size: 16px;'>{store_info.get('상권') if pd.notna(store_info.get('상권')) else 'N/A'}</p>
            </div>
        """, unsafe_allow_html=True)

    with info_col4:
        open_date = store_info.get('개설일', 'N/A')
        
        # 날짜 포맷 변환
        if pd.notna(open_date) and open_date != 'N/A':
            try:
                date_str = str(int(open_date))  # 20220225.0 -> 20220225
                if len(date_str) == 8:
                    year = date_str[:4]
                    month = date_str[4:6]
                    day = date_str[6:8]
                    open_date_display = f"{year}년 {month}월 {day}일"
                else:
                    open_date_display = str(open_date)
            except:
                open_date_display = 'N/A'
        else:
            open_date_display = 'N/A'
        
        st.markdown(f"""
            <div style='background-color: #fff0f5; padding: 15px; border-radius: 10px; border-left: 5px solid #d62728;'>
                <h4 style='margin: 0; color: #d62728;'>📅 개설일</h4>
                <p style='margin: 5px 0 0 0; font-size: 16px;'>{open_date_display}</p>
            </div>
        """, unsafe_allow_html=True)
        
    st.markdown("<br>", unsafe_allow_html=True)
    
    # KPI 메트릭 - 세련된 카드 디자인
    st.markdown("""
        <style>
        .kpi-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 1.5rem;
            border-radius: 15px;
            box-shadow: 0 8px 16px rgba(0,0,0,0.1);
            text-align: center;
            transition: transform 0.3s ease;
        }
        .kpi-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 12px 24px rgba(0,0,0,0.15);
        }
        .kpi-icon {
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
        }
        .kpi-label {
            color: rgba(255,255,255,0.9);
            font-size: 0.9rem;
            font-weight: 500;
            margin-bottom: 0.3rem;
        }
        .kpi-value {
            color: white;
            font-size: 1.8rem;
            font-weight: 700;
        }
        </style>
    """, unsafe_allow_html=True)

    st.markdown("#### 📈 핵심 성과 지표 (KPI)")
    kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)

    kpi_data = [
        ("💰", "매출금액 구간", recent_data.get('매출금액 구간', 'N/A'), "linear-gradient(135deg, #667eea 0%, #764ba2 100%)"),
        ("🛒", "매출건수 구간", recent_data.get('매출건수 구간', 'N/A'), "linear-gradient(135deg, #f093fb 0%, #f5576c 100%)"),
        ("👥", "유니크 고객 수", recent_data.get('유니크 고객 수 구간', 'N/A'), "linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)"),
        ("💵", "객단가 구간", recent_data.get('객단가 구간', 'N/A'), "linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)")
    ]

    for col, (icon, label, value, gradient) in zip([kpi_col1, kpi_col2, kpi_col3, kpi_col4], kpi_data):
        with col:
            st.markdown(f"""
                <div class="kpi-card" style="background: {gradient};">
                    <div class="kpi-icon">{icon}</div>
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{value}</div>
                </div>
            """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    
    # 메인 대시보드
    st.markdown("### 📊 종합 비즈니스 분석")

    # 종합 평가 (상단에 가로로 길게)
    radar_fig, radar_summary, radar_explanations = create_business_strength_radar(integrated_df, selected_store)

    if radar_fig:
        st.markdown(radar_summary, unsafe_allow_html=True)
    else:
        st.info("📊 종합 평가 데이터를 불러올 수 없습니다.")
        
    # Row 1: 3개 컬럼으로 구성
    col1, col2, col3 = st.columns([1.5,2,1.5])

    # 왼쪽: 비즈니스 강점 레이더 + 종합 평가
    with col1:
        st.markdown("#### 💼 비즈니스 강점 분석")
        
        if radar_fig:
            st.plotly_chart(radar_fig, use_container_width=True)
            
            with st.expander("📖 지표 산출 기준 보기"):
                for metric_name, explanation in radar_explanations.items():
                    st.markdown(f"##### {metric_name}")
                    st.markdown(explanation)
        else:
            st.warning("비즈니스 지표 데이터가 없습니다")
        

    # 중간: 상세 레이더 차트 (탭)
    with col2:
        st.markdown("#### 📊 상세 지표 분석")
        charts, radar_insights, comparison_name, radar_interpretation = create_sales_trend_comparison(integrated_df, selected_store)

        if charts:
            tab_names = [chart[0] for chart in charts]
            tabs = st.tabs(tab_names)
            
            for tab, (title, chart) in zip(tabs, charts):
                with tab:
                    st.plotly_chart(chart, use_container_width=True)
            
            with st.expander("📖 상세 해석 보기"):
                st.markdown(radar_interpretation, unsafe_allow_html=True)
        else:
            st.warning("레이더 차트 데이터가 없습니다")

    # 오른쪽: 경쟁 포지션만
    with col3:
        st.markdown("#### 🏆 경쟁 포지션")
        competitive_fig, competitive_interpretation = create_competitive_position(integrated_df, selected_store)
        
        if competitive_fig:
            st.plotly_chart(competitive_fig, use_container_width=True)
            
            with st.expander("📖 해석 보기"):
                st.markdown(competitive_interpretation)
        else:
            st.warning("경쟁 포지션 데이터 없음")
        
    # Row 2
    st.markdown("---")
    st.markdown("#### 👥 고객 분석")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        fig_age = create_customer_segment_pie(integrated_df, selected_store)
        if fig_age:
            st.plotly_chart(fig_age, use_container_width=True)
        else:
            st.info("연령대 데이터 없음")
    
    with col2:
        fig_gender = create_gender_comparison(integrated_df, selected_store)
        if fig_gender:
            st.plotly_chart(fig_gender, use_container_width=True)
        else:
            st.info("성별 데이터 없음")
    
    with col3:
        customer_fig, customer_insight = create_customer_type_pie(integrated_df, selected_store)
        if customer_fig:
            st.plotly_chart(customer_fig, use_container_width=True)
            
            with st.expander("💡 인사이트 보기"):
                st.markdown(customer_insight)
        else:
            st.warning("고객 유형 데이터가 없음")
    
    # Row 3
    st.markdown("---")
    st.markdown("#### 🔄 재방문 분석 & 유동인구")
    col1, col2 = st.columns([1, 2])
    
    with col1:
        fig_retention = create_retention_chart(integrated_df, selected_store)
        if fig_retention:
            st.plotly_chart(fig_retention, use_container_width=True)
        else:
            st.info("재방문 데이터 없음")
    
    with col2:
        if flow_df is not None:
            district_code = get_store_district_code(store_info, flow_df)
            if district_code:
                # 3개의 유동인구 시각화
                fig_flow1, fig_flow2, fig_flow3 = create_flow_analysis_dashboard(
                    flow_df, district_code, store_info
                )
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    if fig_flow1:
                        st.plotly_chart(fig_flow1, use_container_width=True, key="sales_trend")

                with col2:
                    if fig_flow2:
                        st.plotly_chart(fig_flow2, use_container_width=True, key="delivery_ratio")

                with col3:
                    if fig_flow3:
                        st.plotly_chart(fig_flow3, use_container_width=True, key="competitive_position")
                
                # 유동인구 인사이트 분석
                flow_insights = analyze_flow_insights(flow_df, district_code, store_info)
                
            else:
                st.info("유동인구 데이터 없음 (상권 정보가 없는 가맹점)")
        else:
            st.info("유동인구 데이터 없음")
    
    st.markdown("---")
    
    # 인���이트
    st.markdown("## 💡 주요 인사이트")
    
    insight_col1, insight_col2, insight_col3 = st.columns(3)
    
    with insight_col1:
        st.markdown("#### ✅ 강점")
        retention_rate = recent_data.get('재방문 고객 비중', 0)
        if retention_rate > 60:
            st.success(f"✅ 높은 재방문율: {retention_rate:.1f}%")
        
        delivery_ratio = recent_data.get('배달매출금액 비율', 0)
        if delivery_ratio > 30:
            st.success(f"✅ 안정적 배달 매출: {delivery_ratio:.1f}%")
        
        rank_industry = recent_data.get('동일 업종 내 매출 순위 비율', 0)
        if rank_industry <= 30:
            st.success(f"✅ 업종 내 상위권: {rank_industry:.1f}%")
    
    with insight_col2:
        st.markdown("#### ⚠️ 주의사항")
        if retention_rate < 40:
            st.warning(f"⚠️ 재방문율 낮음: {retention_rate:.1f}%")
        
        new_customer = recent_data.get('신규 고객 비중', 0)
        if new_customer < 25:
            st.warning(f"⚠️ 신규 고객 유입 부족: {new_customer:.1f}%")
        
        if rank_industry > 70:
            st.warning(f"⚠️ 업종 내 하위권: {rank_industry:.1f}%")
    
    with insight_col3:
        st.markdown("#### 🎯 제안사항")
        
        # 재방문율 기반 제안
        if retention_rate < 50:
            st.info(f"📌 **재방문 촉진 전략 필요**\n"
                    f"- 근거: 현재 재방문율 {retention_rate:.1f}%로 업계 평균 대비 낮은 수준\n"
                    f"- 제안: 멤버십/쿠폰 프로그램 도입으로 고객 충성도 제고")
        
        # 신규 고객 비율 기반 제안
        if new_customer < 30:
            st.info(f"📌 **신규 고객 유입 강화 필요**\n"
                    f"- 근거: 신규 고객 비율 {new_customer:.1f}%로 성장 동력 부족\n"
                    f"- 제안: SNS 광고 및 지역 제휴 마케팅 통해 신규 고객층 확대")
        
        flow_usage = recent_data.get('유동인구 이용 고객 비율', 0)

        # 유동인구 기반 제안
        if flow_df is not None and district_code:
            flow_insights = analyze_flow_insights(flow_df, district_code, store_info)
            for insight in flow_insights:
                if insight['type'] == 'peak':
                    peak_time = insight['time']
                    st.info(f"📌 **피크타임 집중 운영 전략**\n"
                            f"- 근거: 유동인구 데이터 분석 결과 {peak_time}시 유동량 최대\n"
                            f"- 제안: {peak_time}시 전후 해피아워/타임특가 프로모션 운영")
                elif insight['type'] == 'age':
                    age_group = insight['age_group']
                    st.info(f"📌 **타겟 연령층 맞춤 마케팅**\n"
                            f"- 근거: 상권 유동인구 중 {age_group} 비중 가장 높음\n"
                            f"- 제안: {age_group} 선호 메뉴 개발 및 SNS 채널 집중 공략")
                elif insight['type'] == 'volatility' and 'recommendation' in insight:
                    st.info(f"📌 **유동인구 변동성 대응**\n"
                            f"- 근거: {insight.get('reason', '유동인구 패턴 분석')}\n"
                            f"- 제안: {insight['recommendation']}")
                
if __name__ == "__main__":
    main()