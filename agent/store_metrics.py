"""
가게 성적표 계산 모듈. 화면(웹, Streamlit)과 무관하게 숫자와 문구만 돌려준다. pandas 만 쓴다.

쓰는 곳: scripts/build_dashboard_json.py(웹 JSON 사전 계산), streamlit/pages/1_📊사장님 대시보드.py(그림만 그린다).
점수 식은 strength_parts / strength_scores 에만 적는다. 식을 바꾸면 웹 JSON 을 다시 만든다.
차트 값은 '시리즈' 목록으로 돌려준다: name, x, y, r, theta, labels, values 중 필요한 키와 화면 전용 키(diff, ratio 등).
"""
import numpy as np
import pandas as pd


def num(row, col):
    """행의 값을 숫자로. 없거나 숫자가 아니면 None."""
    v = pd.to_numeric(row.get(col), errors="coerce")
    return None if pd.isna(v) else round(float(v), 2)


def _rows(df, store_id):
    """가맹점의 월별 행(기준년월 순). 없으면 None."""
    rows = df[df['가맹점구분번호'] == store_id]
    return None if rows.empty else rows.sort_values('기준년월')


def district_codes(store_info, flow_df):
    """가맹점 상권에 속한 행정동코드 목록. 상권을 모르면 None.

    주소 문자열 매칭은 4,185곳 중 4,061곳이 실패해 첫 행정동으로 대체됐다. 유동인구 파일의 상권 컬럼으로 잇는다.
    """
    area = store_info.get('상권')
    if pd.isna(area) or '상권' not in flow_df.columns:
        return None
    codes = flow_df.loc[flow_df['상권'] == area, '행정동코드'].unique().tolist()
    return codes or None


# ---------- 비즈니스 강점 6축, 종합 점수, 등급 ----------

def strength_parts(d):
    """6축 점수의 재료(행마다, 각 0~100). 가게별 설명 문구도 이 값을 그대로 쓴다."""
    def col(name, default):
        if name not in d.columns:
            return pd.Series(default, index=d.index, dtype=float)
        return pd.to_numeric(d[name], errors='coerce').fillna(default)

    # 구간은 상대 순위다(1 = 상위 10%, 6 = 하위 10%). 운영개월수도 1 이 가장 오래 운영한 가게다
    # (최근 달 기준 실제 운영개월 중앙값: 1구간 217개월, 6구간 3개월). 이전에는 반대로 읽어 신생 가게가 안정성 만점이었다
    months = col('가맹점 운영개월수 구간', 3)
    level = lambda name: (7 - col(name, 3)) / 6 * 100
    industry_closure = col('동일 업종 내 해지 가맹점 비중', 0)
    area_closure = col('동일 상권 내 해지 가맹점 비중', 0)
    sales_vs_industry = col('동일 업종 매출금액 비율', 100)
    return pd.DataFrame({
        'market_rank_industry': 100 - col('동일 업종 내 매출 순위 비율', 50),
        'market_rank_area': 100 - col('동일 상권 내 매출 순위 비율', 50),
        'sales_vs_industry': sales_vs_industry,
        # 업종 대비 매출은 0~150% 를 0~100점으로 환산한다(1.5배 이상이면 만점). 환산 전에는 시장 경쟁력만 100점을 넘었다
        'sales_score': sales_vs_industry.clip(0, 150) / 1.5,
        'retention': col('재방문 고객 비중', 0),
        'stable_customer': col('거주 이용 고객 비율', 0) + col('직장 이용 고객 비율', 0),
        'new_customer': col('신규 고객 비중', 0),
        'flow_usage': col('유동인구 이용 고객 비율', 0),
        'operation_months': months,
        'growth_score': months / 6 * 100,  # 6구간(가장 최근 개업)이 만점
        'price_level': level('객단가 구간'),
        'sales_level': level('매출금액 구간'),
        'cancel_score': level('취소율 구간'),
        'delivery_ratio': col('배달매출금액 비율', 0),
        'operation_stability': (7 - months) / 6 * 100,  # 1구간(가장 오래 운영)이 만점
        'industry_closure': industry_closure,
        'area_closure': area_closure,
        'closure_risk': 100 - ((industry_closure + area_closure) / 2),
    })


def strength_scores(d):
    """비즈니스 강점 6축 점수(행마다). 가게 점수와 전체 평균이 같은 식을 쓴다."""
    p = strength_parts(d)
    return pd.DataFrame({
        '시장 경쟁력': (p['market_rank_industry'] + p['market_rank_area'] + p['sales_score']) / 3,
        '고객 충성도': p['retention'] * 0.7 + p['stable_customer'] * 0.3,
        '성장 잠재력': p['new_customer'] * 0.5 + p['flow_usage'] * 0.3 + p['growth_score'] * 0.2,
        '수익성': p['price_level'] * 0.4 + p['sales_level'] * 0.4 + p['cancel_score'] * 0.2,
        '디지털 활용': (p['delivery_ratio'] * 2).clip(upper=100),
        '사업 안정성': p['operation_stability'] * 0.6 + p['closure_risk'] * 0.4,
    })


# 등급은 전체 가맹점 안의 위치로 매긴다. 6축의 눈금이 서로 달라(디지털 활용 중앙값 0점, 사업 안정성 최저 40점대)
# 종합 점수의 절대값(예: 70점)에는 뜻이 없고, 실제 최고점도 70점 안팎이다.
# 경계는 원본 데이터의 구간 체계(상위 10/25/50/75/90%)에서 가져왔다: 1~2구간(상위 25%) 우수, 5~6구간(하위 25%) 개선 필요.
GRADE_TOP_PCT, GRADE_BOTTOM_PCT = 25, 25
GRADE_COMMENT = {
    '우수': "전반적으로 경쟁력이 뛰어난 매장입니다. 현재 강점을 유지하면서 약점 보완에 집중하세요.",
    '양호': "평균 수준의 안정적인 운영 중입니다. 핵심 지표 개선으로 한 단계 도약이 가능합니다.",
    '개선 필요': "여러 핵심 지표에서 개선이 필요합니다. 우선순위를 정해 단계적으로 개선하세요.",
}


def overall_scores(df):
    """가맹점별 종합 점수: 가장 최근 달의 6축 평균. 화면의 가게 점수와 같은 식."""
    latest = df.sort_values('기준년월').groupby('가맹점구분번호').tail(1)
    return strength_scores(latest).mean(axis=1)


def grade_cuts(df):
    """(우수 하한, 양호 하한) 점수."""
    s = overall_scores(df)
    return float(s.quantile(1 - GRADE_TOP_PCT / 100)), float(s.quantile(GRADE_BOTTOM_PCT / 100))


def grade_of(score, cuts):
    cut_top, cut_mid = cuts
    assert cut_top >= cut_mid
    return '우수' if score >= cut_top else '양호' if score >= cut_mid else '개선 필요'


def reference(df):
    """전체 가맹점 기준값(6축 평균, 등급 경계). 가게마다 다시 구하지 않도록 한 번 계산해 strength 에 넘긴다."""
    return {'avg': strength_scores(df).mean().to_dict(), 'cuts': grade_cuts(df)}


def strength(df, store_id, ref=None):
    """6축 점수, 종합 점수와 등급, 축별 산출 설명. 가게가 없으면 None."""
    rows = _rows(df, store_id)
    if rows is None:
        return None
    recent_data = rows.iloc[-1]
    ref = ref or reference(df)

    def safe_get(value, default=0):
        return value if pd.notna(value) else default

    one = recent_data.to_frame().T
    scores = strength_scores(one).iloc[0]
    p = strength_parts(one).iloc[0]
    (market_rank_industry, market_rank_area, sales_vs_industry, sales_score, retention, stable_customer,
     new_customer, flow_usage, operation_months, growth_score, price_level, sales_level, cancel_score,
     delivery_ratio, operation_stability, industry_closure, area_closure, closure_risk) = (float(v) for v in p)
    digital_utilization = float(scores['디지털 활용'])
    cancel_rate = safe_get(recent_data.get('취소율 구간'), 3)  # 설명 문구에 보여 줄 원래 구간 값

    # 상세 설명 생성
    metric_explanations = {
        '시장 경쟁력': f"""
**산출 기준:**
- 업종 내 순위: {market_rank_industry:.1f}점 (상위 {100-market_rank_industry:.1f}%)
- 상권 내 순위: {market_rank_area:.1f}점 (상위 {100-market_rank_area:.1f}%)
- 업종 대비 매출: {sales_score:.1f}점 (업종 평균의 {sales_vs_industry:.1f}%, 150% 이상이면 만점)

**해석:** 동종 업체 및 상권 내에서의 상대적 위치를 종합 평가
""",
        '고객 충성도': f"""
**산출 기준:**
- 재방문 고객: {retention:.1f}% (가중치 70%)
- 안정 고객층: {stable_customer:.1f}% (거주+직장, 가중치 30%)

**해석:** 반복 구매 성향이 높은 안정적 고객 기반 평가
""",
        '성장 잠재력': f"""
**산출 기준:**
- 신규 고객 비중: {new_customer:.1f}% (가중치 50%)
- 유동인구 활용: {flow_usage:.1f}% (가중치 30%)
- 신규성 점수: {growth_score:.1f}점 (운영 기간 6구간 중 {operation_months:.0f}번째, 최근에 열수록 높음, 가중치 20%)

**해석:** 신규 고객 유입 및 확장 가능성 평가
""",
        '수익성': f"""
**산출 기준:**
- 객단가 수준: {price_level:.1f}점 (구간 {safe_get(recent_data.get('객단가 구간'), 3)}/6, 가중치 40%)
- 매출 규모: {sales_level:.1f}점 (구간 {safe_get(recent_data.get('매출금액 구간'), 3)}/6, 가중치 40%)
- 취소율: {cancel_score:.1f}점 (구간 {cancel_rate}/6, 가중치 20%)

**해석:** 거래당 수익성과 매출 안정성 종합 평가
""",
        '디지털 활용': f"""
**산출 기준:**
- 배달 매출 비율: {delivery_ratio:.1f}%
- 정규화 점수: {digital_utilization:.1f}점 (50% 이상 시 만점)

**해석:** 배달 플랫폼 등 디지털 채널 활용도
""",
        '사업 안정성': f"""
**산출 기준:**
- 운영 지속성: {operation_stability:.1f}점 (운영 기간 6구간 중 {operation_months:.0f}번째, 오래 운영할수록 높음, 가중치 60%)
- 폐업 리스크: {closure_risk:.1f}점 (업종 {industry_closure:.1f}%, 상권 {area_closure:.1f}% 대비, 가중치 40%)

**해석:** 장기 운영 가능성 및 시장 안정성 평가
"""
    }
    
    categories = list(scores.index)
    store_values = [safe_get(float(v), 50) for v in scores]  # NaN 방지
    avg_values = [safe_get(ref['avg'][k], 50) for k in categories]  # NaN 방지
    overall_score = sum(store_values) / len(store_values)
    avg_score = sum(avg_values) / len(avg_values)
    grade = grade_of(overall_score, ref['cuts'])
    return {
        'categories': categories, 'store_values': store_values, 'avg_values': avg_values,
        'score': overall_score, 'avg_score': avg_score, 'grade': grade, 'cuts': ref['cuts'],
        'comment': GRADE_COMMENT[grade], 'explanations': metric_explanations,
        # 끝 값은 레이더 도형을 닫는 중복
        'series': [{'name': '전체 평균', 'r': avg_values + [avg_values[0]], 'theta': categories + [categories[0]]},
                   {'name': '현재 매장', 'r': store_values + [store_values[0]], 'theta': categories + [categories[0]]}],
    }


# ---------- 자세한 지표 3종(업종/상권 평균 비교)과 해석 문구 ----------

def detail(df, store_id):
    """경쟁력, 운영, 고객 구성 레이더 3종의 값과 해석 문구. 가게가 없으면 None."""
    store_data = _rows(df, store_id)
    if store_data is None:
        return None
    recent_data = store_data.iloc[-1]

    # 업종 및 상권 정보
    industry = recent_data.get('업종', None)
    area = recent_data.get('상권', None)
    industry, area = (None if pd.isna(v) else v for v in (industry, area))  # 결측(pd.NA)은 if 판정에서 오류가 난다

    # 3개 그룹으로 나눔
    group1 = ['배달매출금액 비율', '동일 업종 매출금액 비율', '동일 업종 매출건수 비율',
              '동일 업종 내 매출 순위 비율', '동일 상권 내 매출 순위 비율']
    
    group2 = ['매출금액 구간', '매출건수 구간', '유니크 고객 수 구간', 
              '객단가 구간', '취소율 구간']
    
    group3 = ['재방문 고객 비중', '신규 고객 비중', '거주 이용 고객 비율', 
              '직장 이용 고객 비율', '유동인구 이용 고객 비율']
    
    groups = [group1, group2, group3]
    titles = ['🏆 경쟁력 지표', '📊 운영 지표', '👥 고객 구성']
    subtexts = ['(업종/상권 평균 대비)', '(바깥쪽일수록 우수)', '(고객 비중 %)']
    
    # 평균 계산 (업종 또는 상권)
    if industry:
        comparison_df = df[df['업종'] == industry]
        comparison_label = f'{industry} 평균'
    elif area:
        comparison_df = df[df['상권'] == area]
        comparison_label = f'{area} 평균'
    else:
        comparison_df = df
        comparison_label = '전체 평균'
    
    avg_data = comparison_df.mean(numeric_only=True)
    
    def radar_series(cols):
        # 유효한 컬럼만 선택
        valid_cols = [c for c in cols if c in recent_data.index and pd.notna(recent_data.get(c))]
        
        if len(valid_cols) == 0:
            return None
        
        store_vals = recent_data[valid_cols].astype(float).values
        mean_vals = avg_data[valid_cols].astype(float).values
        
        # 구간 지표는 역전환 (1이 좋음, 6이 나쁨 -> 역전)
        # 제목·부제에는 '구간'이 없어 반전이 한 번도 적용되지 않았다. 컬럼명으로 판단한다
        if '구간' in ' '.join(valid_cols):
            store_vals = 7 - store_vals
            mean_vals = 7 - mean_vals
        
        # 순위 비율도 역전환 (낮을수록 좋음)
        if '순위' in ' '.join(valid_cols):
            store_vals_adj = []
            mean_vals_adj = []
            for i, col in enumerate(valid_cols):
                if '순위' in col:
                    store_vals_adj.append(100 - store_vals[i])
                    mean_vals_adj.append(100 - mean_vals[i])
                else:
                    store_vals_adj.append(store_vals[i])
                    mean_vals_adj.append(mean_vals[i])
            store_vals = np.array(store_vals_adj)
            mean_vals = np.array(mean_vals_adj)
        
        # 라벨 단축
        short_labels = {
            '배달매출금액 비율': '배달매출',
            '동일 업종 매출금액 비율': '업종매출',
            '동일 업종 매출건수 비율': '업종건수',
            '동일 업종 내 매출 순위 비율': '업종순위',
            '동일 상권 내 매출 순위 비율': '상권순위',
            '매출금액 구간': '매출규모',
            '매출건수 구간': '거래건수',
            '유니크 고객 수 구간': '고객수',
            '객단가 구간': '객단가',
            '취소율 구간': '취소율',
            '재방문 고객 비중': '재방문',
            '신규 고객 비중': '신규고객',
            '거주 이용 고객 비율': '거주고객',
            '직장 이용 고객 비율': '직장고객',
            '유동인구 이용 고객 비율': '유동인구'
        }
        
        labels = [short_labels.get(c, c) for c in valid_cols]

        return [{'name': comparison_label, 'r': mean_vals.tolist() + [mean_vals[0]], 'theta': labels + [labels[0]]},
                {'name': '현재 매장', 'r': store_vals.tolist() + [store_vals[0]], 'theta': labels + [labels[0]]}]

    charts = []
    for cols, title, subtext in zip(groups, titles, subtexts):
        series = radar_series(cols)
        if series:
            charts.append((title, subtext, series))

    # 인사이트 생성
    insights = []
    
    # 경쟁력 평가
    if '동일 업종 매출금액 비율' in recent_data.index:
        industry_sales = recent_data.get('동일 업종 매출금액 비율', 100)
        if industry_sales > 110:
            insights.append(f"✅ **업종 대비 매출**: {industry_sales:.1f}% (우수)")
        elif industry_sales < 90:
            insights.append(f"⚠️ **업종 대비 매출**: {industry_sales:.1f}% (개선 필요)")
    
    # 순위 평가
    if '동일 업종 내 매출 순위 비율' in recent_data.index:
        rank = recent_data.get('동일 업종 내 매출 순위 비율', 50)
        if rank <= 30:
            insights.append(f"🏆 **업종 내 순위**: 상위 {rank:.1f}%")
        elif rank > 50:
            insights.append(f"📈 **업종 내 순위**: 상위 {rank:.1f}% (순위 개선 필요)")
    
    # 고객 구성 평가
    retention = recent_data.get('재방문 고객 비중', 0)
    new_cust = recent_data.get('신규 고객 비중', 0)
    
    if retention > 50:
        insights.append(f"💎 **고객 충성도 우수**: 재방문 {retention:.1f}%")
    elif new_cust > 50:
        insights.append(f"🌱 **신규 유입 활발**: 신규고객 {new_cust:.1f}%")
    
    insight_text = "\n\n".join(insights) if insights else "인사이트 데이터 부족"
    
    # 상세 해석 텍스트 생성
    store_name = recent_data.get('가맹점명', f'가맹점 {store_id}')
    industry_sales = recent_data.get('동일 업종 매출금액 비율', 100)
    industry_rank = recent_data.get('동일 업종 내 매출 순위 비율', 50)
    area_rank = recent_data.get('동일 상권 내 매출 순위 비율', 50)
    retention = recent_data.get('재방문 고객 비중', 0)
    new_cust = recent_data.get('신규 고객 비중', 0)
    sales_section = recent_data.get('매출금액 구간', 4)
    price_section = recent_data.get('객단가 구간', 4)
    cancel_section = recent_data.get('취소율 구간', 4)
    residential = recent_data.get('거주 이용 고객 비율', 0)
    office = recent_data.get('직장 이용 고객 비율', 0)
    floating = recent_data.get('유동인구 이용 고객 비율', 0)

    # 경쟁력 분석
    if industry_sales >= 110:
        sales_comment = f"업종 평균 대비 **{industry_sales:.1f}%** 로 🔥 **우수한 성과**를 보이고 있습니다. 현재의 경쟁력을 유지하면서 시장 점유율 확대에 집중할 시점입니다."
    elif industry_sales >= 90:
        sales_comment = f"업종 평균 대비 **{industry_sales:.1f}%** 로 ✅ **평균 수준**을 유지하고 있습니다. 차별화 전략을 통해 한 단계 도약할 수 있는 기회가 있습니다."
    else:
        sales_comment = f"업종 평균 대비 **{industry_sales:.1f}%** 로 ⚠️ **개선이 필요한 상황**입니다. 메뉴 구성, 가격 정책, 마케팅 전략 등을 전면 재검토할 것을 권장합니다."

    if industry_rank <= 30:
        rank_comment = f"**{industry}** 업종 내에서 상위 **{industry_rank:.1f}%** 🏆로 **상위권**에 위치해 있습니다."
        rank_suggestion = "리더십을 유지하기 위한 지속적인 품질 관리가 중요합니다."
    elif industry_rank <= 50:
        rank_comment = f"**{industry}** 업종 내에서 상위 **{industry_rank:.1f}%** ✅로 **중위권**에 해당합니다."
        rank_suggestion = "상위권 진입을 위해 고객 경험 개선과 마케팅 강화가 필요합니다."
    else:
        rank_comment = f"**{industry}** 업종 내에서 상위 **{industry_rank:.1f}%** 📈로 **하위권**에 머물고 있어 개선이 시급합니다."
        rank_suggestion = "경쟁사 벤치마킹과 차별화된 가치 제안을 통해 순위 개선에 집중해야 합니다."

    if pd.isna(area_rank):
        area_comment = "상권 내 순위 정보가 없어 상권 비교는 하지 않았습니다."
    elif area_rank <= 30:
        area_comment = f"**{area}** 상권 내에서는 상위 **{area_rank:.1f}%** 로 지역 내 입지가 견고합니다."
    elif area_rank <= 50:
        area_comment = f"**{area}** 상권 내에서는 상위 **{area_rank:.1f}%** 로 중간 수준의 경쟁력을 보입니다."
    else:
        area_comment = f"**{area}** 상권 내에서는 상위 **{area_rank:.1f}%** 로 지역 내 경쟁력 강화가 필요합니다."
    
    # 운영 지표 분석
    if sales_section <= 2:
        sales_operation = f"매출 규모는 **상위 구간({7-sales_section:.0f}/6)** 🔥에 속해 안정적인 매출 기반을 갖추고 있습니다."
    elif sales_section <= 4:
        sales_operation = f"매출 규모는 **중간 구간({7-sales_section:.0f}/6)**으로, 프로모션과 신메뉴 출시로 매출 증대를 꾀할 수 있습니다."
    else:
        sales_operation = f"매출 규모는 **하위 구간({7-sales_section:.0f}/6)** 📈으로, 고객 유입 확대를 위한 적극적인 마케팅이 필요합니다."

    if price_section <= 2:
        price_operation = f"객단가는 **상위 구간({7-price_section:.0f}/6)** 💰으로 프리미엄 포지셔닝에 성공했습니다."
    elif price_section <= 4:
        price_operation = f"객단가는 **중간 구간({7-price_section:.0f}/6)**으로, 추가 메뉴 제안이나 세트 구성으로 상향 가능성이 있습니다."
    else:
        price_operation = f"객단가는 **하위 구간({7-price_section:.0f}/6)**으로, 사이드 메뉴 강화나 번들링 전략이 필요합니다."

    if cancel_section <= 2:
        cancel_operation = f"취소율은 **낮은 수준({7-cancel_section:.0f}/6)** ✅으로 운영이 안정적입니다."
    elif cancel_section <= 4:
        cancel_operation = f"취소율은 **보통 수준({7-cancel_section:.0f}/6)**으로, 주문 확인 프로세스 개선을 고려해볼 만합니다."
    else:
        cancel_operation = f"취소율은 **높은 수준({7-cancel_section:.0f}/6)** ⚠️으로, 메뉴 정확도와 배달 시간 관리에 주의가 필요합니다."

    # 고객 구성 분석
    retention_pct = f"{retention:.1f}%"
    new_cust_pct = f"{new_cust:.1f}%"
    residential_pct = f"{residential:.1f}%"
    office_pct = f"{office:.1f}%"
    floating_pct = f"{floating:.1f}%"

    if retention > 60:
        retention_analysis = f"재방문 고객 비중이 <b>{retention_pct}</b> 💎로 <b>매우 높아</b> 고객 충성도가 탄탄합니다."
        retention_suggestion = "현재의 서비스 품질을 유지하면서 VIP 프로그램 도입을 검토하세요."
    elif retention > 40:
        retention_analysis = f"재방문 고객 비중이 <b>{retention_pct}</b>로 양호한 편입니다."
        retention_suggestion = "멤버십 혜택이나 쿠폰 제공으로 충성도를 더욱 높일 수 있습니다."
    else:
        retention_analysis = f"재방문 고객 비중이 <b>{retention_pct}</b> 📈로 <b>낮은 편</b>이어서 고객 이탈이 우려됩니다."
        retention_suggestion = "재방문 유도 프로그램(적립, 할인쿠폰)을 시급히 도입해야 합니다."

    if new_cust > 50:
        new_cust_analysis = f"신규 고객 비중은 <b>{new_cust_pct}</b> 🌱로 <b>높아</b> 시장 확장이 활발합니다."
        new_cust_suggestion = "이들을 단골로 전환시키는 것이 다음 과제입니다."
    elif new_cust > 30:
        new_cust_analysis = f"신규 고객 비중은 <b>{new_cust_pct}</b>로 적정 수준입니다."
        new_cust_suggestion = ""
    else:
        new_cust_analysis = f"신규 고객 비중은 <b>{new_cust_pct}</b>로 낮아 성장 동력이 약합니다."
        new_cust_suggestion = "SNS 마케팅이나 제휴 프로모션으로 신규 유입을 늘려야 합니다."

    # 고객 유형별 전략
    dominant_type = max([('거주', residential), ('직장', office), ('유동', floating)], key=lambda x: x[1])
    if dominant_type[0] == '거주' and dominant_type[1] > 40:
        customer_type_analysis = f"<b>거주 고객</b> 비중이 <b>{residential_pct}</b>로 가장 높아 지역 주민 중심의 안정적인 고객층을 확보했습니다."
        customer_type_suggestion = "지역 커뮤니티와의 연계 강화(동네 행사 협찬 등)가 효과적입니다."
    elif dominant_type[0] == '직장' and dominant_type[1] > 40:
        customer_type_analysis = f"<b>직장 고객</b> 비중이 <b>{office_pct}</b>로 가장 높아 업무 지구의 특성을 잘 활용하고 있습니다."
        customer_type_suggestion = "평일 점심/저녁 시간대 회전율 향상과 테이크아웃 편의성 개선에 집중하세요."
    elif dominant_type[0] == '유동' and dominant_type[1] > 40:
        customer_type_analysis = f"<b>유동인구</b> 비중이 <b>{floating_pct}</b>로 가장 높아 일회성 고객 의존도가 높습니다."
        customer_type_suggestion = "재방문 유도 장치(쿠폰, SNS 팔로우 혜택)를 마련해 고정 고객으로 전환하는 전략이 필수입니다."
    else:
        customer_type_analysis = f"거주({residential_pct}), 직장({office_pct}), 유동({floating_pct})이 <b>고르게 분포</b>되어 있습니다."
        customer_type_suggestion = "다양한 고객층을 만족시키는 균형 잡힌 메뉴 구성이 중요합니다."

    interpretation = f"""
    ##### 📊 **{store_name}** 종합 분석 리포트
    ##### 🏆 업종/상권 내 경쟁력 지표 분석

    **{store_name}**은 **{industry}** 업종과 비교했을 때, 
    {sales_comment}

    {rank_comment} {rank_suggestion}

    {area_comment}

    > 💡 **종합 제언**: {"업종 내 입지가 탄탄하므로 현재 전략을 유지하면서 세부 최적화에 집중하세요." if industry_rank <= 30 else "경쟁력 강화를 위해 **가격 경쟁력**, **메뉴 차별화**, **고객 서비스 개선** 중 우선순위를 정해 집중 투자가 필요합니다." if industry_rank <= 50 else "⚠️ **긴급 개선 필요** - 벤치마킹을 통한 전면적인 사업 전략 재수립을 권장합니다."}

    ##### 📊 운영 지표 분석

    {sales_operation} 
    {price_operation} 
    {cancel_operation}

    > 💡 **운영 제언**: {"현재 운영 효율이 우수하므로 품질 유지에 집중하세요." if sales_section <= 2 and cancel_section <= 3 else "매출 증대를 위해 **피크타임 운영 최적화**와 **메뉴 구성 재검토**를 고려하세요." if sales_section > 2 else "취소율 관리를 위해 **주문 프로세스 점검**과 **배달 파트너 교육**이 필요합니다." if cancel_section > 4 else "안정적인 운영을 유지하고 있습니다."}


    ##### 👥 고객 구성 분석

    {retention_analysis} {retention_suggestion}
    {new_cust_analysis} {new_cust_suggestion}
    {customer_type_analysis} {customer_type_suggestion}

    > 💡 **고객 전략 제언**: {"재방문율과 신규 유입이 모두 양호하여 성장 기반이 탄탄합니다. 현재 방향을 유지하세요." if retention > 50 and new_cust > 30 else "재방문율 개선이 최우선 과제입니다. **멤버십 프로그램** 도입을 적극 검토하세요." if retention < 40 else "신규 고객 유입 확대를 위한 **마케팅 투자**가 필요합니다." if new_cust < 30 else "균형 잡힌 성장을 이어가고 있습니다."}

    ---

    **📌 비교 기준**: {comparison_label}  
    **📈 차트 해석**: 파란선(우리 매장)이 회색선(평균)보다 바깥쪽에 있을수록 해당 지표가 우수함을 의미합니다.
    """
    
    return {'charts': charts, 'insight_text': insight_text, 'comparison_label': comparison_label, 'interpretation': interpretation}


# ---------- 매출 순위 ----------

def rank_evaluation(value):
    """순위 비율(낮을수록 좋음) → (평가, 설명)."""
    if value <= 30:
        return '우수', '상위 30% 이내'
    elif value <= 50:
        return '보통', '상위 50% 이내'
    else:
        return '개선 필요', '하위 50%'


def compete(df, store_id):
    """업종·상권 내 매출 순위 비율과 전체 평균, 해석 문구. 가게가 없으면 None."""
    rows = _rows(df, store_id)
    if rows is None:
        return None
    recent_data = rows.iloc[-1]

    categories = ['업종 내 매출 순위', '상권 내 매출 순위']
    values = [
        recent_data.get('동일 업종 내 매출 순위 비율', 0),
        recent_data.get('동일 상권 내 매출 순위 비율', 0)
    ]
    avg_industry = df['동일 업종 내 매출 순위 비율'].mean()
    avg_area = df['동일 상권 내 매출 순위 비율'].mean()
    eval_industry = rank_evaluation(values[0])
    eval_area = rank_evaluation(values[1])

    interpretation = f"""
    **📊 경쟁력 분석 결과**

    - **업종 내 순위**: {values[0]:.1f}% → {eval_industry[0]} ({eval_industry[1]})
      - 전체 평균({avg_industry:.1f}%) 대비 {values[0] - avg_industry:+.1f}%p

    - **상권 내 순위**: {values[1]:.1f}% → {eval_area[0]} ({eval_area[1]})
      - 전체 평균({avg_area:.1f}%) 대비 {values[1] - avg_area:+.1f}%p

    💡 **해석 가이드**
    - 순위 비율 30% 이하: 상위권 (우수)
    - 순위 비율 30~50%: 중위권 (보통)
    - 순위 비율 50% 초과: 하위권 (개선 필요)
    """
    return {
        'evals': [eval_industry, eval_area], 'interpretation': interpretation,
        'series': [{'name': '현재 가맹점', 'x': categories, 'y': values},
                   {'name': '전체 평균', 'x': categories, 'y': [avg_industry, avg_area]}],
    }


# ---------- 손님 구성 ----------

AGE_GROUPS = {'20대↓': '20대이하', '30대': '30대', '40대': '40대', '50대': '50대', '60대↑': '60대이상'}


def customer_age(df, store_id):
    """나이대별 손님 비중(최근 달). male, female 은 화면의 툴팁용."""
    rows = _rows(df, store_id)
    if rows is None:
        return None
    recent_data = rows.iloc[-1]
    male = [recent_data.get(f'남성 {a} 고객 비중', 0) for a in AGE_GROUPS.values()]
    female = [recent_data.get(f'여성 {a} 고객 비중', 0) for a in AGE_GROUPS.values()]
    return [{'labels': list(AGE_GROUPS), 'values': [m + f for m, f in zip(male, female)], 'male': male, 'female': female}]


def customer_gender(df, store_id):
    """성별 손님 비중(최근 달)."""
    age = customer_age(df, store_id)
    if age is None:
        return None
    return [{'labels': ['남성', '여성'], 'values': [sum(age[0]['male']), sum(age[0]['female'])]}]


def customer_type(df, store_id):
    """거주, 직장, 유동인구 손님 비율과 유형 해석. 가게가 없으면 None."""
    rows = _rows(df, store_id)
    if rows is None:
        return None
    recent_data = rows.iloc[-1]

    customer_types = {
        '거주 고객': recent_data.get('거주 이용 고객 비율', 0),
        '직장 고객': recent_data.get('직장 이용 고객 비율', 0),
        '유동인구': recent_data.get('유동인구 이용 고객 비율', 0)
    }
    max_type = max(customer_types, key=customer_types.get)
    max_value = customer_types[max_type]

    insights = []
    if customer_types['거주 고객'] > 50:
        insights.append("**거주 고객 중심형** - 지역 주민 충성도가 높음. 멤버십/정기 프로모션 효과적")
    elif customer_types['직장 고객'] > 50:
        insights.append("**직장 고객 중심형** - 평일 점심/저녁 시간대 집중. 테이크아웃/배달 강화 필요")
    elif customer_types['유동인구'] > 50:
        insights.append("**유동인구 중심형** - 일회성 고객 많음. 재방문 유도 전략 필수")
    else:
        insights.append(f"**균형형** - {max_type}이 {max_value:.1f}%로 가장 높으나 고르게 분포")
    if customer_types['유동인구'] > 30:
        insights.append("⚠️ 유동인구 비중이 높아 날씨/계절 영향을 많이 받을 수 있음")
    if customer_types['거주 고객'] < 20 and customer_types['직장 고객'] < 20:
        insights.append("💡 거주/직장 고객 비중이 낮음. SNS 마케팅으로 지역 인지도 제고 필요")

    return {'max_type': max_type, 'max_value': max_value, 'insight_text': "\n\n".join(insights),
            'series': [{'labels': list(customer_types.keys()), 'values': list(customer_types.values())}]}


def retention(df, store_id):
    """월별 재방문, 신규 손님 비중. diff 는 전월 대비 변화(화면의 툴팁용). 끝의 두 시리즈는 최근 달 한 점."""
    rows = _rows(df, store_id)
    if rows is None:
        return None
    x = list(rows['기준년월'])
    series = [{'name': name, 'x': x, 'y': rows[col].tolist(), 'diff': rows[col].diff().tolist()}
              for name, col in (('재방문', '재방문 고객 비중'), ('신규', '신규 고객 비중'))]
    last = rows.iloc[-1]
    series += [{'name': name, 'x': [last['기준년월']], 'y': [last[col]]}
               for name, col in (('최근(재방문)', '재방문 고객 비중'), ('최근(신규)', '신규 고객 비중'))]
    return series


def insights(recent):
    """'강점과 살펴볼 점', 제안 규칙(최근 달 한 행 기준).
    shortcut: Streamlit main() 의 st.success/warning/info 조건과 같은 규칙을 따로 적음, Streamlit 화면을 지우거나 main() 이 이 함수를 쓰게 하면 해소"""
    ret, new, rank, deliv = (num(recent, c) for c in
                             ("재방문 고객 비중", "신규 고객 비중", "동일 업종 내 매출 순위 비율", "배달매출금액 비율"))
    lt = lambda v, x: v is not None and v < x
    gt = lambda v, x: v is not None and v > x
    strengths, warns, sugg = [], [], []
    if gt(ret, 60): strengths.append(f"높은 재방문율: {ret:.1f}%")
    if gt(deliv, 30): strengths.append(f"안정적 배달 매출: {deliv:.1f}%")
    if rank is not None and rank <= 30: strengths.append(f"업종 내 상위권: {rank:.1f}%")
    if lt(ret, 40): warns.append(f"재방문율 낮음: {ret:.1f}%")
    if lt(new, 25): warns.append(f"신규 고객 유입 부족: {new:.1f}%")
    if gt(rank, 70): warns.append(f"업종 내 하위권: {rank:.1f}%")
    if lt(ret, 50):
        sugg.append({"title": "재방문 촉진 전략 필요", "reason": f"현재 재방문율 {ret:.1f}%로 업계 평균 대비 낮은 수준",
                     "action": "멤버십/쿠폰 프로그램 도입으로 고객 충성도 제고"})
    if lt(new, 30):
        sugg.append({"title": "신규 고객 유입 강화 필요", "reason": f"신규 고객 비율 {new:.1f}%로 성장 동력 부족",
                     "action": "SNS 광고 및 지역 제휴 마케팅 통해 신규 고객층 확대"})
    return {"strengths": strengths, "warnings": warns, "suggestions": sugg}


# ---------- 유동인구(상권 단위) ----------

FLOW_AGE_GROUPS = {
    '10대↓': ['남자0세부터9세생활인구수', '남자10세부터14세생활인구수',
              '여자0세부터9세생활인구수', '여자10세부터14세생활인구수'],
    '10대': ['남자15세부터19세생활인구수', '여자15세부터19세생활인구수'],
    '20대': ['남자20세부터24세생활인구수', '남자25세부터29세생활인구수',
            '여자20세부터24세생활인구수', '여자25세부터29세생활인구수'],
    '30대': ['남자30세부터34세생활인구수', '남자35세부터39세생활인구수',
            '여자30세부터34세생활인구수', '여자35세부터39세생활인구수'],
    '40대': ['남자40세부터44세생활인구수', '남자45세부터49세생활인구수',
            '여자40세부터44세생활인구수', '여자45세부터49세생활인구수'],
    '50대': ['남자50세부터54세생활인구수', '남자55세부터59세생활인구수',
            '여자50세부터54세생활인구수', '여자55세부터59세생활인구수'],
    '60대↑': ['남자60세부터64세생활인구수', '남자65세부터69세생활인구수', '남자70세이상생활인구수',
             '여자60세부터64세생활인구수', '여자65세부터69세생활인구수', '여자70세이상생활인구수']
}


def flow(flow_df, district_code):
    """상권 유동인구의 시간대별 합계, 나이대, 성별 시리즈. 자료가 없으면 None."""
    # shortcut: 상권에 속한 행정동(1~2개)의 평균, 합계가 필요하면 상권 단위로 먼저 합산
    district_data = flow_df[flow_df['행정동코드'].isin(district_code)].copy()
    if district_data.empty:
        return None

    # 1. 시간대별 총 유동인구. 피크타임은 상위 30%
    time_avg = district_data.groupby('시간대구분')['총생활인구수'].mean().reset_index()
    time_avg = time_avg.sort_values('시간대구분')
    threshold = time_avg['총생활인구수'].quantile(0.7)
    time = [{'x': time_avg['시간대구분'].tolist(), 'y': time_avg['총생활인구수'].tolist(),
             'is_peak': (time_avg['총생활인구수'] >= threshold).tolist(), 'avg': time_avg['총생활인구수'].mean()}]

    # 2. 시간대별 나이대 분포
    time_age_data = []
    for t in district_data['시간대구분'].unique():
        time_data = district_data[district_data['시간대구분'] == t]
        for age_group, cols in FLOW_AGE_GROUPS.items():
            total = sum([time_data[col].mean() for col in cols if col in time_data.columns])
            time_age_data.append({'시간대': t, '연령대': age_group, '인구수': total})
    time_age_df = pd.DataFrame(time_age_data)
    age = []
    for age_group in FLOW_AGE_GROUPS.keys():
        data = time_age_df[time_age_df['연령대'] == age_group].sort_values('시간대')
        age.append({'name': age_group, 'x': data['시간대'].tolist(), 'y': data['인구수'].tolist()})

    # 3. 시간대별 성별
    male_cols = [col for col in district_data.columns if col.startswith('남자') and '생활인구수' in col]
    female_cols = [col for col in district_data.columns if col.startswith('여자') and '생활인구수' in col]
    time_gender = []
    for t in sorted(district_data['시간대구분'].unique()):
        time_data = district_data[district_data['시간대구분'] == t]
        male_total = sum([time_data[col].mean() for col in male_cols])
        female_total = sum([time_data[col].mean() for col in female_cols])
        total = male_total + female_total
        if total > 0:
            time_gender.append({'시간대': t, '남성': male_total, '여성': female_total,
                                '남성비율': male_total / total * 100, '여성비율': female_total / total * 100})
    gender_df = pd.DataFrame(time_gender, columns=['시간대', '남성', '여성', '남성비율', '여성비율'])
    gender = [{'name': g, 'x': gender_df['시간대'].tolist(), 'y': gender_df[g].tolist(), 'ratio': gender_df[g + '비율'].tolist()}
              for g in ('남성', '여성')]

    return {'time': time, 'age': age, 'gender': gender}


def flow_insights(flow_df, district_code):
    """유동인구 기반 인사이트 분석"""
    # shortcut: 상권에 속한 행정동(1~2개)의 평균, 합계가 필요하면 상권 단위로 먼저 합산
    district_data = flow_df[flow_df['행정동코드'].isin(district_code)].copy()
    
    if district_data.empty:
        return []
    
    insights = []
    
    # 1. 피크타임 분석
    time_avg = district_data.groupby('시간대구분')['총생활인구수'].mean()
    peak_time = time_avg.idxmax()
    peak_value = time_avg.max()
    off_time = time_avg.idxmin()
    
    insights.append({
        'type': 'peak',
        'message': f"📍 피크타임: {peak_time}시 (평균 {peak_value:,.0f}명)",
        'value': peak_value,
        'time': peak_time
    })
    
    # 2. 주요 연령대 분석
    age_cols_20s = ['남자20세부터24세생활인구수', '남자25세부터29세생활인구수',
                    '여자20세부터24세생활인구수', '여자25세부터29세생활인구수']
    age_cols_30s = ['남자30세부터34세생활인구수', '남자35세부터39세생활인구수',
                    '여자30세부터34세생활인구수', '여자35세부터39세생활인구수']
    age_cols_40s = ['남자40세부터44세생활인구수', '남자45세부터49세생활인구수',
                    '여자40세부터44세생활인구수', '여자45세부터49세생활인구수']
    
    total_20s = sum([district_data[col].mean() for col in age_cols_20s if col in district_data.columns])
    total_30s = sum([district_data[col].mean() for col in age_cols_30s if col in district_data.columns])
    total_40s = sum([district_data[col].mean() for col in age_cols_40s if col in district_data.columns])
    total_flow = district_data['총생활인구수'].mean()
    
    age_ratios = {
        '20대': (total_20s / total_flow * 100) if total_flow > 0 else 0,
        '30대': (total_30s / total_flow * 100) if total_flow > 0 else 0,
        '40대': (total_40s / total_flow * 100) if total_flow > 0 else 0
    }
    
    dominant_age = max(age_ratios, key=age_ratios.get)
    insights.append({
        'type': 'age',
        'message': f"👥 주요 유동인구: {dominant_age} ({age_ratios[dominant_age]:.1f}%)",
        'value': age_ratios[dominant_age],
        'age_group': dominant_age
    })
    
    # 3. 성별 분석
    male_cols = [col for col in district_data.columns if col.startswith('남자') and '생활인구수' in col]
    female_cols = [col for col in district_data.columns if col.startswith('여자') and '생활인구수' in col]
    
    male_total = sum([district_data[col].mean() for col in male_cols])
    female_total = sum([district_data[col].mean() for col in female_cols])
    
    if male_total + female_total > 0:
        male_ratio = male_total / (male_total + female_total) * 100
        dominant_gender = "남성" if male_ratio > 50 else "여성"
        dominant_ratio = max(male_ratio, 100 - male_ratio)
        
        insights.append({
            'type': 'gender',
            'message': f"⚖️ 성별 비중: {dominant_gender} 우세 ({dominant_ratio:.1f}%)",
            'value': dominant_ratio,
            'gender': dominant_gender
        })
    
    # 4. 시간대 변동성 분석
    time_std = time_avg.std()
    time_mean = time_avg.mean()
    cv = (time_std / time_mean * 100) if time_mean > 0 else 0
    
    if cv > 30:
        insights.append({
            'type': 'volatility',
            'message': f"⚠️ 시간대별 유동인구 변동이 큼 (변동계수: {cv:.1f}%)",
            'value': cv,
            'recommendation': "피크타임 집중 마케팅 권장"
        })
    
    return insights
