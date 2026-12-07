"""
Marketing MultiAgent System  - Integrated with Real Data Logic
==================================================================
서브그래프 구조 + 실제 PCA 가중치 기반 분석
"""
# GRPC 및 로깅 경고 메시지 완전히 무시
import os
import warnings

# GRPC 관련 경고 완전 제거
os.environ['GRPC_VERBOSITY'] = 'ERROR'
os.environ['GRPC_TRACE'] = ''
os.environ['GRPC_VERBOSITY'] = 'NONE'
os.environ['GLOG_minloglevel'] = '3'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

import json
import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, TypedDict, Literal
from pathlib import Path
import warnings
import time
from datetime import datetime, date, timedelta
from dotenv import dotenv_values, load_dotenv

env_path = Path(__file__).resolve().parents[2] / ".env"  # 저장소 루트 .env
load_dotenv(dotenv_path=env_path)
# Gemini 키는 저장소 루트 .env 를 우선하고 GOOGLE_API_KEY만 사용합니다.
google_api_key = dotenv_values(env_path, interpolate=False).get("GOOGLE_API_KEY")
if google_api_key is not None:
    os.environ["GOOGLE_API_KEY"] = google_api_key
warnings.filterwarnings('ignore')
import logging
logging.getLogger('absl').setLevel(logging.ERROR)

# Langchain & Langgraph
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

# ============================================================================
# Configuration
# ============================================================================

import sys as _sys_path_guard
_sys_path_guard.path.append(str(Path(__file__).resolve().parent.parent))  # agent/ (data_store)
import data_store
from prompt import render  # 프롬프트 문구는 agent/prompt/*.j2
from llm import invoke_structured  # 모든 LLM 호출은 스키마로 고정된 출력을 받는다

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")  # agent/data (실제 로딩은 data_store)
DEFAULT_CONTENT_CHANNELS = ["Instagram", "Naver Blog"]  # prompt/content_channel.j2 의 채널명과 맞춘다

# Super Graph 노드 → (진행 단계 키, 이름). 단계 키는 progress_callback 의 두 번째 인자로 나가고
# 화면(web/app/agent/page.tsx 의 STAGES)이 '지금 도는 단계'를 표시할 때 쓴다. 키를 바꾸면 화면도 같이 고친다
STAGES = {
    "market_analysis_team": ("market", "시장 분석팀"),
    "strategy_planning_team": ("strategy", "전략 수립팀"),
    "generate_comprehensive_report": ("output", "종합 보고서 작성"),
    "generate_tactical_card": ("output", "상황 전술 카드 작성"),
    "generate_content_guide": ("output", "콘텐츠 가이드 작성"),
}

# ============================================================================
# 1. Data Models
# ============================================================================

class PCAxisInterpretation(BaseModel):
    """PCA 축 해석"""
    axis: str
    interpretation: str
    top_features: List[Dict] = []

class ClusterProfile(BaseModel):
    """클러스터 프로파일"""
    cluster_id: str
    cluster_name: str
    store_count: int
    pc1_mean: float
    pc2_mean: float
    characteristics: str

class StorePosition(BaseModel):
    """가맹점 포지션"""
    store_id: str
    store_name: str
    industry: str
    pc1_score: float
    pc2_score: float
    cluster_id: str
    cluster_name: str
    competitor_count: int

class WhiteSpace(BaseModel):
    """빈 포지션"""
    pc1_coord: float
    pc2_coord: float
    distance_to_nearest_cluster: float
    opportunity_score: float
    reasoning: str

class StoreRawData(BaseModel):
    """가맹점 원본 데이터"""
    store_id: str
    store_name: str
    industry: str
    commercial_area: str
    monthly_sales: Optional[float] = None
    customer_count: Optional[int] = None
    avg_transaction: Optional[float] = None
    raw_features: Dict = {}

class STPOutput(BaseModel):
    """STP 분석 결과"""
    cluster_profiles: List[ClusterProfile]
    pc_axis_interpretation: Dict[str, PCAxisInterpretation]
    target_cluster_id: str
    target_cluster_name: str
    store_current_position: Optional[StorePosition]
    white_spaces: List[WhiteSpace] = []
    recommended_white_space: Optional[WhiteSpace]
    nearby_competitors: List[Dict] = []
    store_raw_data: Optional[StoreRawData] = None

class StrategyCard(BaseModel):
    """전략 카드"""
    card_id: int
    title: str
    positioning_concept: str
    strategy_4p: Dict[str, str]
    expected_outcome: str
    priority: str
    data_evidence: List[str]

# ── LLM 출력 스키마 (invoke_structured 로 강제) ──────────────────────────────
# Gemini 는 자유 형식 Dict 를 스키마로 받지 못해서 필드를 모두 명시한다.

class StrategyCardDraft(BaseModel):
    """전략 카드 1장 (LLM 출력). 화면용 StrategyCard 로 변환해서 쓴다."""
    title: str = Field(description="전략 제목, 10자 안팎")
    product: str = Field(description="제품/메뉴 전략. 4P 운영 데이터의 수치를 인용")
    price: str = Field(description="가격 전략. 수치 인용")
    place: str = Field(description="유통/채널 전략. 수치 인용")
    promotion: str = Field(description="프로모션 전략. 수치 인용")
    positioning_concept: str = Field(description="타겟 고객에게 전달할 차별화 메시지 한 문장")
    expected_outcome: str = Field(description="기대 효과. 목표 수치는 '목표'라고 밝힌다")
    priority: Literal["High", "Medium", "Low"]
    data_evidence: List[str] = Field(description="이 카드가 근거로 쓴 지표. '지표명 값' 형태, 2~5개")

class StrategyCardsOutput(BaseModel):
    """4P 전략 에이전트 출력"""
    cards: List[StrategyCardDraft] = Field(description="서로 방향이 다른 전략 카드 3장")
    recommended_card: int = Field(description="추천 카드 번호 (1, 2, 3 중 하나)")
    recommendation_reason: str = Field(description="추천 이유. 근거 지표 포함, 2문장 이내")

class Strategy4PDetail(BaseModel):
    product: str
    price: str
    place: str
    promotion: str

class ActionStep(BaseModel):
    action: str = Field(description="무엇을 하는지")
    timing: str = Field(description="언제 (예: 1주차, 매주 금요일)")
    kpi: str = Field(description="확인할 지표")

class ReportOutput(BaseModel):
    """종합 보고서 내용 (LLM 출력). 마크다운은 prompt/report_render.j2 가 만든다."""
    summary: str = Field(description="상황과 추천 방향 요약, 3문장 이내")
    diagnosis: List[str] = Field(description="핵심 진단 3~5개. 항목마다 지표와 값 포함")
    stp_interpretation: str = Field(description="시장 내 위치가 이 가게에 뜻하는 바")
    recommended_strategy: Strategy4PDetail = Field(description="추천 카드의 4P를 실행 관점에서 구체화")
    alternatives: List[str] = Field(description="추천하지 않은 카드별로 언제 선택하면 좋은지 한 줄씩")
    action_plan: List[ActionStep] = Field(description="실행 순서대로 4~6개")
    risks: List[str] = Field(description="주의할 점 2~3개")

class TacticalAction(BaseModel):
    name: str = Field(description="액션명")
    how: str = Field(description="구체적으로 무엇을 어떻게 하는지")
    store_basis: str = Field(description="활용한 가맹점 특성/지표와 값")
    situation_link: str = Field(description="상황(날씨/이벤트/사용자 요청)과의 연결")
    expected_effect: str = Field(description="기대 효과")
    budget_manwon: int = Field(description="예산, 만원 단위 정수")

class TacticalCardOutput(BaseModel):
    """상황 전술 카드 내용 (LLM 출력). 마크다운은 prompt/tactical_render.j2 가 만든다."""
    headline: str = Field(description="이번 전술 한 줄 요약")
    actions: List[TacticalAction] = Field(description="즉시 실행 가능한 액션 3개")
    expected_sales: str = Field(description="매출 기대 효과")
    expected_new_customers: str = Field(description="신규 고객 기대 효과")
    expected_revisit: str = Field(description="재방문 기대 효과")

# ============================================================================
# 2. State Definitions
# ============================================================================

class MarketAnalysisState(TypedDict):
    """Market Analysis Team State"""
    # 누적 리듀서(operator.add)를 쓰지 않는다: 노드가 state 전체를 돌려주므로 노드를 지날 때마다 목록이 2배가 됐다
    messages: List[BaseMessage]
    target_store_id: str
    target_store_name: str
    current_agent: str
    stp_output: Optional[STPOutput]
    store_raw_data: Optional[StoreRawData]
    next: str

class StrategyPlanningState(TypedDict):
    """Strategy Planning Team State"""
    messages: List[BaseMessage]
    user_query: str  # 🔥 사용자 요청 추가
    task_type: str
    stp_output: STPOutput
    store_raw_data: Optional[StoreRawData]
    situation: Optional[Dict]
    target_market_id: Optional[str]
    period_start: Optional[str]
    period_end: Optional[str]
    current_agent: str
    stp_validation_result: Optional[Dict]
    data_4p_mapped: Optional[Dict]  # 🔥 4P 매핑 데이터
    llm_raw_strategy_output: Optional[str]  # 🔥 LLM 원본 응답 (디버깅용)
    strategy_cards: List[StrategyCard]
    selected_strategy: Optional[StrategyCard]
    recommendation_reason: str  # 추천 카드를 고른 이유 (LLM)
    execution_plan: str
    next: str

class SupervisorState(TypedDict):
    """Top-Level Supervisor State"""
    messages: List[BaseMessage]
    user_query: str
    target_store_id: str
    target_store_name: str
    task_type: Literal["종합_전략_수립", "상황_전술_제안", "콘텐츠_생성_가이드"]

    # 상황 전술용
    target_market_id: Optional[str]
    period_start: Optional[str]
    period_end: Optional[str]
    situation_context: Optional[Dict]
    collect_mode: str  # "weather_only" | "event_only" (여기 없으면 그래프가 값을 버린다)

    # 콘텐츠 생성용
    content_channels: Optional[List[str]]

    # 공통
    stp_output: Optional[STPOutput]
    store_raw_data: Optional[StoreRawData]
    data_4p_mapped: Optional[Dict]  # 전략 팀의 4P 매핑 데이터 (보고서, 전술, 콘텐츠가 같이 쓴다)
    strategy_cards: List[StrategyCard]
    selected_strategy: Optional[StrategyCard]
    recommendation_reason: str
    execution_plan: str

    # 출력 형태별
    final_report: str
    tactical_card: Optional[str]
    content_guide: Optional[Dict]

    next: str

# ============================================================================
# 3. PrecomputedPositioningLoader (실제 데이터 기반)
# ============================================================================

class PrecomputedPositioningLoader:
    """사전 계산된 포지셔닝 데이터 로더 - PCA 가중치 기반 해석"""

    def __init__(self, data_dir: str = DATA_DIR):
        self.data_dir = Path(data_dir)
        self.pca_loadings = None
        self.cluster_profiles = None
        self.store_positioning = None

    def load_all_data(self):
        """데이터 로드"""
        try:
            self.pca_loadings = data_store.load("pca_components_by_industry")
            self.cluster_profiles = data_store.load("kmeans_clusters_by_industry")

            # store_segmentation_final_re에 이미 모든 필요한 컬럼이 있음
            # (가맹점구분번호, 가맹점명, 업종, 상권, pc1_x, pc2_y, cluster_id, n_clusters 등)
            self.store_positioning = data_store.load("store_segmentation_final_re")

            # cluster metadata 생성
            self._generate_cluster_metadata()

            print("✅ STP 데이터 로드 완료")

        except Exception as e:
            print(f"⚠️  데이터 로드 실패: {e}")
            self.pca_loadings = pd.DataFrame()
            self.cluster_profiles = pd.DataFrame()
            self.store_positioning = pd.DataFrame()

    def _generate_cluster_metadata(self):
        """cluster_name 및 characteristics 생성"""

        def make_characteristics(pc1, pc2):
            chars = []
            if pc1 > 1.0:
                chars.append("높은 성장률")
            elif pc1 < -1.0:
                chars.append("매출 감소")
            else:
                chars.append("안정적 매출")

            if pc2 > 1.0:
                chars.append("치열한 경쟁")
            elif pc2 < -1.0:
                chars.append("경쟁 낮음")
            else:
                chars.append("보통 경쟁")
            return ", ".join(chars)

        cp = self.cluster_profiles
        if 'cluster_name' not in cp.columns:
            # 화면, 프롬프트, 보고서에 그대로 나가는 이름이다. 이름이 빈칸인 예전 파일은 "그룹 2"로 둔다
            cp['cluster_name'] = cp['클러스터 ID'].map(lambda cid: f"그룹 {str(cid).split()[-1]}")
            # modeling/segmentation.ipynb 가 붙인 이름이 있으면 그것을 쓴다
            if '클러스터명' in cp.columns:
                cp['cluster_name'] = cp['클러스터명'].where(cp['클러스터명'].notna(), cp['cluster_name'])

        if 'characteristics' not in cp.columns:
            cp['characteristics'] = cp.apply(
                lambda x: make_characteristics(
                    x['PC1 평균 (X)'],
                    x['PC2 평균 (Y)']
                ),
                axis=1
            )
            # PC 축 의미는 업종마다 달라 위 문구가 이름과 어긋난다. 위험·성과 점수가 있으면 그 값으로 설명한다
            if {'R(위험)', 'P(성과)'} <= set(cp.columns):
                scored = cp['R(위험)'].notna()
                cp.loc[scored, 'characteristics'] = cp[scored].apply(
                    lambda x: f"업종 평균 대비 위험 점수 {x['R(위험)']:+.2f}, 성과 점수 {x['P(성과)']:+.2f}", axis=1)
                if '선택된 K' in cp.columns:
                    cp.loc[~scored & (cp['선택된 K'] == 1), 'characteristics'] = "점포 수가 적어 업종 전체가 단일 경쟁 그룹"

    def get_pc_axis_interpretation(self, industry: str) -> Dict[str, PCAxisInterpretation]:
        """✅ PC축 해석 - PCA 가중치 상위 3개 요인 기반"""
        df = self.pca_loadings[self.pca_loadings['업종'] == industry].copy()
        df = df.dropna(subset=['PC1 가중치', 'PC2 가중치'])  # 점포 1개 업종은 가중치가 빈칸 → 기본 해석

        if df.empty:
            return {
                'PC1': PCAxisInterpretation(axis='PC1', interpretation='매출 규모 vs 고객 적합도', top_features=[]),
                'PC2': PCAxisInterpretation(axis='PC2', interpretation='경쟁 강도 vs 성장성', top_features=[])
            }

        # PC1 상위 3개 요인
        df['PC1_abs'] = df['PC1 가중치'].abs()
        pc1_top = df.nlargest(3, 'PC1_abs')
        pc1_features = [
            {
                '속성': row['원본 데이터 속성(예)'],
                '가중치': round(row['PC1 가중치'], 2),
                '설명': row['속성 설명']
            }
            for _, row in pc1_top.iterrows()
        ]

        # PC2 상위 3개 요인
        df['PC2_abs'] = df['PC2 가중치'].abs()
        pc2_top = df.nlargest(3, 'PC2_abs')
        pc2_features = [
            {
                '속성': row['원본 데이터 속성(예)'],
                '가중치': round(row['PC2 가중치'], 2),
                '설명': row['속성 설명']
            }
            for _, row in pc2_top.iterrows()
        ]

        pc1_interp = f"{pc1_features[0]['속성']} vs {pc1_features[1]['속성']}" if len(pc1_features) >= 2 else "매출 vs 성장"
        pc2_interp = f"{pc2_features[0]['속성']} vs {pc2_features[1]['속성']}" if len(pc2_features) >= 2 else "경쟁 vs 안정"

        return {
            'PC1': PCAxisInterpretation(axis='PC1', interpretation=pc1_interp, top_features=pc1_features),
            'PC2': PCAxisInterpretation(axis='PC2', interpretation=pc2_interp, top_features=pc2_features)
        }

    def get_cluster_profiles(self, industry: str) -> List[ClusterProfile]:
        """✅ 클러스터 프로파일 조회"""
        df = self.cluster_profiles[self.cluster_profiles['업종'] == industry]

        profiles = []
        for _, row in df.iterrows():
            profiles.append(ClusterProfile(
                cluster_id=str(row['클러스터 ID']),
                cluster_name=row['cluster_name'],
                store_count=int(row['경쟁 그룹 수']),
                pc1_mean=float(row['PC1 평균 (X)']),
                pc2_mean=float(row['PC2 평균 (Y)']),
                characteristics=row['characteristics']
            ))
        return profiles

    def get_store_position(self, store_id: str) -> Optional[StorePosition]:
        """✅ 가맹점 포지션 조회"""
        df = self.store_positioning[self.store_positioning['가맹점구분번호'] == store_id]
        if df.empty:
            return None

        row = df.iloc[0]

        cluster_info = self.cluster_profiles[
            (self.cluster_profiles['업종'] == row['업종']) &
            (self.cluster_profiles['클러스터 ID'] == row['cluster_id'])
        ]

        cluster_name = cluster_info.iloc[0]['cluster_name'] if not cluster_info.empty else row['cluster_id']

        return StorePosition(
            store_id=row['가맹점구분번호'],
            store_name=row['가맹점명'],
            industry=row['업종'],
            pc1_score=float(row['pc1_x']),
            pc2_score=float(row['pc2_y']),
            cluster_id=str(row['cluster_id']),
            cluster_name=cluster_name,
            competitor_count=int(row.get('n_clusters', 0))
        )

    def find_nearby_competitors(self, store_id: str, radius: float = 1.5) -> List[Dict]:
        """✅ 근접 경쟁자 찾기 (유클리드 거리)"""
        position = self.get_store_position(store_id)
        if not position:
            return []

        df = self.store_positioning[self.store_positioning['업종'] == position.industry]
        df = df[df['가맹점구분번호'] != store_id].copy()

        df['distance'] = np.sqrt(
            (df['pc1_x'] - position.pc1_score) ** 2 +
            (df['pc2_y'] - position.pc2_score) ** 2
        )

        nearby = df[df['distance'] <= radius].sort_values('distance')

        competitors = []
        for _, row in nearby.head(10).iterrows():
            cluster_info = self.cluster_profiles[
                (self.cluster_profiles['업종'] == row['업종']) &
                (self.cluster_profiles['클러스터 ID'] == row['cluster_id'])
            ]
            cluster_name = cluster_info.iloc[0]['cluster_name'] if not cluster_info.empty else row['cluster_id']

            competitors.append({
                'store_id': row['가맹점구분번호'],
                'store_name': row['가맹점명'],
                'cluster': cluster_name,
                'distance': round(row['distance'], 2)
            })

        return competitors

    def find_white_spaces(self, industry: str, grid_resolution: int = 20, min_distance: float = 0.8) -> List[Dict]:
        """✅ White Space 탐지 (그리드 기반)"""
        df = self.store_positioning[self.store_positioning['업종'] == industry]
        if df.empty:
            return []

        pc1_min, pc1_max = df['pc1_x'].min(), df['pc1_x'].max()
        pc2_min, pc2_max = df['pc2_y'].min(), df['pc2_y'].max()

        pc1_grid = np.linspace(pc1_min, pc1_max, grid_resolution)
        pc2_grid = np.linspace(pc2_min, pc2_max, grid_resolution)

        white_spaces = []
        for pc1 in pc1_grid:
            for pc2 in pc2_grid:
                distances = np.sqrt((df['pc1_x'] - pc1) ** 2 + (df['pc2_y'] - pc2) ** 2)
                min_dist = distances.min()

                if min_dist >= min_distance:
                    white_spaces.append({
                        'pc1_coord': float(pc1),
                        'pc2_coord': float(pc2),
                        'distance_to_nearest': float(min_dist),
                        'opportunity_score': float(min(min_dist / 2.0, 1.0))
                    })

        white_spaces.sort(key=lambda x: x['opportunity_score'], reverse=True)
        return white_spaces[:10]

    def get_store_raw_data(self, store_id: str) -> Optional[StoreRawData]:
        """가맹점 원본 데이터 조회"""
        position = self.get_store_position(store_id)
        if not position:
            return None

        df = self.store_positioning[self.store_positioning['가맹점구분번호'] == store_id]
        if df.empty:
            return None

        row = df.iloc[0]

        # 폐업 위험: 원값(중앙값 0.007, 최대 0.93)은 읽기 어려워 전체 가맹점 중 순위로 바꾼다.
        # 업종 내 순위는 업종 절반이 16곳 이하라 너무 거칠다. 점수가 높을수록 폐업 비율이 높다(데이터로 확인).
        risk_all = self.store_positioning['risk_score_xgb'].dropna()
        risk = row.get('risk_score_xgb')
        risk_top_pct = round(float((risk_all >= risk).mean() * 100), 1) if pd.notna(risk) and len(risk_all) else None

        return StoreRawData(
            store_id=position.store_id,
            store_name=position.store_name,
            industry=position.industry,
            commercial_area=row['상권'] if isinstance(row.get('상권'), str) else 'N/A',  # 상권이 빈칸인 가게(15곳)는 NA 라서 검증 오류가 났다
            monthly_sales=row.get('monthly_sales'),
            customer_count=row.get('customer_count'),
            avg_transaction=row.get('avg_transaction'),
            raw_features={
                'comp_intensity': row.get('comp_intensity'),
                'market_churn_rate_4w': row.get('market_churn_rate_4w'),
                'customer_fit_score': row.get('customer_fit_score'),
                'risk_score_xgb': row.get('risk_score_xgb'),
                'risk_top_pct': risk_top_pct,  # 위험도 상위 n% (작을수록 위험)
                'risk_store_count': int(len(risk_all))
            }
        )

# ============================================================================
# 4. Market Analysis Team Agents (실제 데이터 사용)
# ============================================================================

def segmentation_agent(state: MarketAnalysisState) -> MarketAnalysisState:
    """Segmentation Agent - 실제 PCA 가중치 기반"""
    print("\n[Segmentation] 시장 군집 분석 중...")

    loader = PrecomputedPositioningLoader()
    loader.load_all_data()

    position = loader.get_store_position(state['target_store_id'])
    if not position:
        state['messages'].append(AIMessage(content=f"❌ 가맹점 정보를 찾을 수 없습니다: {state['target_store_id']}"))
        # 빈 STP output 생성
        state['stp_output'] = STPOutput(
            cluster_profiles=[],
            pc_axis_interpretation={
                'PC1': PCAxisInterpretation(axis='PC1', interpretation='데이터 없음', top_features=[]),
                'PC2': PCAxisInterpretation(axis='PC2', interpretation='데이터 없음', top_features=[])
            },
            target_cluster_id="",
            target_cluster_name="N/A",
            store_current_position=None,
            recommended_white_space=None,
            nearby_competitors=[]
        )
        state['next'] = END
        return state

    industry = position.industry

    # ✅ 실제 PC축 해석 (가중치 기반)
    pc_interp = loader.get_pc_axis_interpretation(industry)

    # ✅ 실제 클러스터 프로파일
    cluster_profiles = loader.get_cluster_profiles(industry)

    state['stp_output'] = STPOutput(
        cluster_profiles=cluster_profiles,
        pc_axis_interpretation=pc_interp,
        target_cluster_id=cluster_profiles[0].cluster_id if cluster_profiles else "0",
        target_cluster_name=cluster_profiles[0].cluster_name if cluster_profiles else "N/A",
        store_current_position=None,
        recommended_white_space=None,
        nearby_competitors=[]
    )

    state['current_agent'] = "targeting"
    state['next'] = "targeting_agent"
    return state

def targeting_agent(state: MarketAnalysisState) -> MarketAnalysisState:
    """Targeting Agent - 가맹점 위치 파악"""
    print("[Targeting] 타겟 군집 선정 중...")

    # stp_output이 없으면 종료
    if not state.get('stp_output'):
        state['next'] = END
        return state

    loader = PrecomputedPositioningLoader()
    loader.load_all_data()

    position = loader.get_store_position(state['target_store_id'])
    if not position:
        state['messages'].append(AIMessage(content=f"❌ 가맹점 포지션을 찾을 수 없습니다: {state['target_store_id']}"))
        state['next'] = END
        return state

    state['stp_output'].store_current_position = position
    state['stp_output'].target_cluster_id = position.cluster_id
    state['stp_output'].target_cluster_name = position.cluster_name

    state['current_agent'] = "positioning"
    state['next'] = "positioning_agent"
    return state

def positioning_agent(state: MarketAnalysisState) -> MarketAnalysisState:
    """Positioning Agent - White Space 탐지"""
    print("[Positioning] 차별화 포지션 탐색 중...")

    # stp_output이나 position이 없으면 종료
    if not state.get('stp_output') or not state['stp_output'].store_current_position:
        state['next'] = END
        return state

    loader = PrecomputedPositioningLoader()
    loader.load_all_data()

    position = state['stp_output'].store_current_position

    # ✅ 근접 경쟁자 찾기
    competitors = loader.find_nearby_competitors(state['target_store_id'], radius=1.5)
    state['stp_output'].nearby_competitors = competitors

    # ✅ White Space 탐지
    white_spaces_raw = loader.find_white_spaces(position.industry, grid_resolution=20, min_distance=0.8)

    if white_spaces_raw:
        ws_data = white_spaces_raw[0]
        recommended_ws = WhiteSpace(
            pc1_coord=ws_data['pc1_coord'],
            pc2_coord=ws_data['pc2_coord'],
            distance_to_nearest_cluster=ws_data['distance_to_nearest'],
            opportunity_score=ws_data['opportunity_score'],
            reasoning="경쟁이 적은 블루오션 영역 (그리드 기반 탐지)"
        )
        state['stp_output'].recommended_white_space = recommended_ws

    # ✅ StoreRawData 추가
    store_raw_data = loader.get_store_raw_data(state['target_store_id'])
    state['store_raw_data'] = store_raw_data
    state['stp_output'].store_raw_data = store_raw_data

    state['current_agent'] = "completed"
    state['next'] = END
    return state

# ============================================================================
# 5. Strategy Planning Team Agents (🔥 4P 데이터 매핑 통합)
# ============================================================================

# 4P 데이터 매퍼 임포트
try:
    import sys
    from pathlib import Path
    # agents/ 디렉토리에서 실행 시 상위 디렉토리 추가
    parent_dir = Path(__file__).parent.parent
    if str(parent_dir) not in sys.path:
        sys.path.insert(0, str(parent_dir))

    from data_mapper_for_4p import DataLoaderFor4P, DataMapperFor4P
    HAS_4P_MAPPER = True
except ImportError as e:
    print(f"⚠️  data_mapper_for_4p 모듈 없음 - 기본 모드로 실행 (상세: {e})")
    HAS_4P_MAPPER = False

def build_analysis_context(state: Dict[str, Any]) -> Dict[str, Any]:
    """앞 단계(시장 분석, 4P 매핑) 결과를 뒤 에이전트 프롬프트에 넘길 형태로 모은다.

    prompt/_analysis_context.j2 가 이 dict 를 `ctx` 로 받아 4P 전략, 보고서, 전술 카드, 콘텐츠 프롬프트에
    같은 블록으로 넣는다. 새 분석 결과를 뒤 단계에 넘기려면 여기와 그 템플릿만 고치면 된다.
    """
    stp = state['stp_output']
    pos = stp.store_current_position
    raw = state.get('store_raw_data') or stp.store_raw_data
    features = raw.raw_features if raw else {}

    axes = []
    for name, score in (('PC1', pos.pc1_score), ('PC2', pos.pc2_score)):
        info = stp.pc_axis_interpretation.get(name)
        # LLM 과 보고서에는 컬럼명(avg_survival_months) 대신 한글 설명(평균 생존개월수)을 쓴다
        labels = [f.get('설명') or f['속성'] for f in info.top_features] if info else []
        axes.append({
            "name": name,
            "score": score,
            "interpretation": " vs ".join(labels[:2]) if len(labels) >= 2 else (info.interpretation if info else "해석 없음"),
            "features": ", ".join(f"{label}({f['가중치']})" for label, f in zip(labels, info.top_features)) if info else "",
        })

    data_4p = {}
    for p_type in ('Product', 'Price', 'Place', 'Promotion'):
        p_data = (state.get('data_4p_mapped') or {}).get(p_type)
        if not isinstance(p_data, dict):
            continue
        sources = [
            {
                "source": src.get('source', ''),
                "metrics": ", ".join(f"{k} {v}" for k, v in src.get('metrics', {}).items()),
                "insights": ", ".join(f"{k} {v}" for k, v in src.get('insights', {}).items()),
            }
            for src in p_data.get('data_sources', []) if isinstance(src, dict)
        ]
        if sources:
            data_4p[p_type] = sources

    return {
        "store_name": state.get('target_store_name') or pos.store_name,
        "industry": pos.industry,
        "area": raw.commercial_area if raw and isinstance(raw.commercial_area, str) and raw.commercial_area != 'N/A' else None,
        "axes": axes,
        "cluster_name": pos.cluster_name,
        "cluster": next((c for c in stp.cluster_profiles if c.cluster_name == pos.cluster_name), None),
        "competitors": stp.nearby_competitors,
        "white_space": stp.recommended_white_space,
        "risk_top_pct": features.get('risk_top_pct'),
        "risk_store_count": features.get('risk_store_count'),
        "data_4p": data_4p,
    }

def stp_validation_agent(state: StrategyPlanningState) -> StrategyPlanningState:
    """
    🔥 STP Validation Agent - 4P 데이터 매핑 포함

    - STP 출력 구조 검증
    - 4P 데이터 매핑 (가맹점별)
    - Segmentation/Targeting/Positioning 적합도 평가
    """
    print("\n[STP Validation] STP 분석 결과 검증 중...")

    stp = state['stp_output']
    store_id = stp.store_current_position.store_id

    # 기본 검증
    validation = {
        "is_valid": True,
        "cluster_count": len(stp.cluster_profiles),
        "has_position": stp.store_current_position is not None,
        "has_white_space": stp.recommended_white_space is not None,
        "nearby_competitors_count": len(stp.nearby_competitors)
    }

    state['stp_validation_result'] = validation

    # 🔥 4P 데이터 로드 및 매핑
    if HAS_4P_MAPPER:
        try:
            print("   📊 가맹점 데이터를 4P 전략에 매핑 중...")

            loader_4p = DataLoaderFor4P()
            loader_4p.load_all()

            mapper = DataMapperFor4P(loader_4p)
            data_4p = mapper.get_all_4p_data(store_id)

            # 🔥 데이터 타입 검증
            if not isinstance(data_4p, dict):
                print(f"   ⚠️  4P 데이터 타입 오류: {type(data_4p)}")
                data_4p = {}

            state['data_4p_mapped'] = data_4p
            print(f"   ✓ 4P 데이터 매핑 완료: {len(data_4p)} 전략 유형")

            # 데이터 요약 로그
            for p_type, p_data in data_4p.items():
                if isinstance(p_data, dict):
                    source_count = len(p_data.get('data_sources', []))
                    print(f"      - {p_type}: {source_count}개 데이터 소스")
                else:
                    print(f"      - {p_type}: 타입 오류 ({type(p_data)})")

        except Exception as e:
            print(f"   ⚠️  4P 매핑 실패: {e}")
            state['data_4p_mapped'] = {}
    else:
        print("   ℹ️  4P Mapper 미설치: 기본 데이터로 진행")
        state['data_4p_mapped'] = {}

    state['current_agent'] = "strategy_4p"
    state['next'] = "strategy_4p_agent"
    return state

def _generate_fallback_cards(stp: STPOutput, data_4p_summary: Dict, evidence: List[str]) -> List[StrategyCard]:
    """LLM 호출이 실패했을 때 쓰는 폴백 전략 카드"""
    cards = []

    # 데이터에서 인사이트 추출
    product_insight = "제품 다양화"
    price_insight = "경쟁력 있는 가격 책정"
    place_insight = "접근성 개선"
    promotion_insight = "타겟 마케팅 강화"

    if data_4p_summary:
        if 'Product' in data_4p_summary and data_4p_summary['Product'].get('insights'):
            insight = data_4p_summary['Product']['insights'][0]
            keys = [k for k in insight.keys() if k != 'source']
            if keys:
                product_insight = str(insight[keys[0]])[:100]

        if 'Price' in data_4p_summary and data_4p_summary['Price'].get('insights'):
            insight = data_4p_summary['Price']['insights'][0]
            keys = [k for k in insight.keys() if k != 'source']
            if keys:
                price_insight = str(insight[keys[0]])[:100]

        if 'Place' in data_4p_summary and data_4p_summary['Place'].get('insights'):
            insight = data_4p_summary['Place']['insights'][0]
            keys = [k for k in insight.keys() if k != 'source']
            if keys:
                place_insight = str(insight[keys[0]])[:100]

        if 'Promotion' in data_4p_summary and data_4p_summary['Promotion'].get('insights'):
            insight = data_4p_summary['Promotion']['insights'][0]
            keys = [k for k in insight.keys() if k != 'source']
            if keys:
                promotion_insight = str(insight[keys[0]])[:100]

    strategies = [
        {
            "title": "데이터 기반 성장 전략",
            "positioning": f"{stp.target_cluster_name} 타겟 차별화",
            "product": product_insight,
            "price": price_insight,
            "place": place_insight,
            "promotion": promotion_insight,
            "outcome": "시장 점유율 확대 및 매출 증대",
            "priority": "High"
        },
        {
            "title": "고객 경험 최적화 전략",
            "positioning": "고객 만족도 극대화",
            "product": f"고객 니즈 반영: {product_insight}",
            "price": f"가치 기반 가격: {price_insight}",
            "place": f"편의성 강화: {place_insight}",
            "promotion": f"맞춤형 커뮤니케이션: {promotion_insight}",
            "outcome": "고객 충성도 향상 및 재방문율 증가",
            "priority": "Medium"
        },
        {
            "title": "경쟁 우위 확보 전략",
            "positioning": f"경쟁자 대비 차별화 ({len(stp.nearby_competitors)}개 경쟁점 분석)",
            "product": f"차별화된 제품: {product_insight}",
            "price": f"전략적 가격: {price_insight}",
            "place": f"채널 최적화: {place_insight}",
            "promotion": f"브랜드 강화: {promotion_insight}",
            "outcome": "경쟁 우위 확보 및 시장 선도",
            "priority": "Medium"
        }
    ]

    for i, strat in enumerate(strategies, 1):
        cards.append(StrategyCard(
            card_id=i,
            title=strat["title"],
            positioning_concept=strat["positioning"],
            strategy_4p={
                "product": strat["product"],
                "price": strat["price"],
                "place": strat["place"],
                "promotion": strat["promotion"]
            },
            expected_outcome=strat["outcome"],
            priority=strat["priority"],
            data_evidence=evidence[:5]
        ))

    return cards

def strategy_4p_agent(state: StrategyPlanningState) -> StrategyPlanningState:
    """🔥 4P Strategy Agent - 분석 결과를 근거로 전략 카드 3장과 추천 카드를 만든다 (구조화 출력)"""
    print("[4P Strategy] 데이터 기반 3개 전략 카드 생성 중...")

    stp = state['stp_output']
    user_query = state.get('user_query', '')  # 🔥 사용자 요청 가져오기

    # 기본 쿼리 "Analyze <가맹점명>"은 사용자 요청으로 보지 않는다
    has_user_query = bool(user_query and user_query.strip() and user_query != f"Analyze {stp.store_current_position.store_name}")

    prompt = render(
        "strategy_4p",
        ctx=build_analysis_context(state),
        has_user_query=has_user_query,
        user_query=user_query,
    )

    try:
        output = invoke_structured(StrategyCardsOutput, prompt, role="strategy", temperature=0.7)
        state['llm_raw_strategy_output'] = output.model_dump_json()

        strategy_cards = [
            StrategyCard(
                card_id=i,
                title=draft.title,
                positioning_concept=draft.positioning_concept,
                strategy_4p={"product": draft.product, "price": draft.price, "place": draft.place, "promotion": draft.promotion},
                expected_outcome=draft.expected_outcome,
                priority=draft.priority,
                data_evidence=draft.data_evidence,
            )
            for i, draft in enumerate(output.cards[:3], 1)
        ]
        if not strategy_cards:
            raise ValueError("전략 카드가 비어 있다")

        # 추천 번호가 범위를 벗어나면 1번 카드
        recommended = output.recommended_card if 1 <= output.recommended_card <= len(strategy_cards) else 1
        selected = strategy_cards[recommended - 1]
        reason = output.recommendation_reason

        print(f"   ✓ {len(strategy_cards)}개 전략 카드 생성 완료 (추천: {recommended}번)")
        for card in strategy_cards:
            print(f"      {card.card_id}. {card.title} (우선순위: {card.priority})")

    except Exception as e:
        print(f"   ⚠️  전략 카드 생성 실패 - 폴백 전략 사용: {e}")
        pc1_info = stp.pc_axis_interpretation['PC1']
        pc2_info = stp.pc_axis_interpretation['PC2']
        evidence = [
            f"PC1: {pc1_info.interpretation}",
            f"PC2: {pc2_info.interpretation}",
            f"근접 경쟁자: {len(stp.nearby_competitors)}개"
        ]
        data_4p_summary = {
            p_type: {"insights": [src['insights'] for src in p_data.get('data_sources', []) if isinstance(src, dict) and 'insights' in src]}
            for p_type, p_data in (state.get('data_4p_mapped') or {}).items() if isinstance(p_data, dict)
        }
        strategy_cards = _generate_fallback_cards(stp, data_4p_summary, evidence)
        selected = strategy_cards[0]
        reason = ""

    state['strategy_cards'] = strategy_cards
    state['selected_strategy'] = selected
    state['recommendation_reason'] = reason
    state['execution_plan'] = ""  # 실행 계획은 생략
    state['current_agent'] = "completed"
    state['next'] = END
    return state

# ============================================================================
# 6. Supervisor
# ============================================================================

def top_supervisor_node(state: SupervisorState) -> SupervisorState:
    """Top Supervisor - 작업 유형별 라우팅"""
    task_type = state['task_type']
    print(f"\n[Supervisor] 작업 유형: {task_type}")

    # 1단계: Market Analysis Team (모든 경우 필수)
    if not state.get('stp_output'):
        print("[Supervisor] → Market Analysis Team")
        state['next'] = "market_analysis_team"
        return state

    # 2단계: Strategy Planning Team (모든 경우 필수)
    if not state.get('strategy_cards'):
        print(f"[Supervisor] → Strategy Planning Team ({task_type})")
        state['next'] = "strategy_planning_team"
        return state

    # 3단계: 최종 보고서 생성 (작업 유형별 분기)
    if task_type == "종합_전략_수립":
        print("[Supervisor] → 종합 보고서 생성")
        state['next'] = "generate_comprehensive_report"
    elif task_type == "상황_전술_제안":
        print("[Supervisor] → 전술 카드 생성")
        state['next'] = "generate_tactical_card"
    elif task_type == "콘텐츠_생성_가이드":
        print("[Supervisor] → 콘텐츠 가이드 생성")
        state['next'] = "generate_content_guide"
    else:
        print("[Supervisor] → 기본 보고서 생성")
        state['next'] = "generate_comprehensive_report"

    return state

def generate_comprehensive_report_node(state: SupervisorState) -> SupervisorState:
    """📊 종합 전략 수립 보고서 - 분석 결과와 전략 카드 3장을 모두 받아 구조화 출력 → 고정 목차로 렌더"""
    print("\n[Report] 종합 전략 보고서 생성 중...")

    ctx = build_analysis_context(state)
    selected = state['selected_strategy']
    reason = state.get('recommendation_reason', '')
    user_query = state.get('user_query', '')

    prompt = render(
        "report",
        ctx=ctx,
        cards=state['strategy_cards'],
        selected=selected,
        recommendation_reason=reason,
        has_user_query=bool(user_query and user_query.strip() and user_query != f"Analyze {state.get('target_store_name', '')}"),
        user_query=user_query,
    )

    try:
        report = invoke_structured(ReportOutput, prompt, role="report", temperature=0.3)
    except Exception as e:
        # 여기서 예외가 올라가면 잡 전체가 실패해 이미 만든 시장 분석과 전략 카드까지 잃는다. 보고서 자리에 추천 전략을 넣는다
        print(f"   ⚠️  보고서 생성 실패 - 추천 전략으로 대체: {e}")
        state['final_report'] = render("output_fallback", heading="📊 마케팅 종합 전략 보고서", what="보고서 본문",
                                       selected=selected, recommendation_reason=reason, situation_summary="")
    else:
        state['final_report'] = render("report_render", report=report, ctx=ctx, selected=selected, recommendation_reason=reason)
    state['next'] = END
    return state


def _collect_situation(market_id: str, period_start: str, period_end: str, user_query: str, collect_mode: str) -> Optional[Dict]:
    """상황 정보(날씨 또는 행사) 수집. 전술 카드와 콘텐츠 가이드가 같이 쓴다. 실패하면 None."""
    situation_info = None
    try:
        from agents.situation_agent import collect_situation_info

        # 🔍 디버깅: 상황 수집 파라미터 확인
        print(f"   🔍 상황 수집 파라미터:")
        print(f"      - market_id: {market_id}")
        print(f"      - period_start: {period_start}")
        print(f"      - period_end: {period_end}")
        print(f"      - user_query: '{user_query}'")
        print(f"      - collect_mode: {collect_mode}")

        print(f"   📊 상황 정보 수집 중...")

        situation_info = collect_situation_info(
            market_id=market_id,
            period_start=period_start,
            period_end=period_end,
            user_query=user_query,
            collect_mode=collect_mode  # 사용자 선택 모드 전달
        )

        # 🔍 디버깅: 상황 수집 결과 확인
        print(f"   🔍 situation_info 상세:")
        print(f"      - 타입: {type(situation_info)}")
        if isinstance(situation_info, dict):
            print(f"      - 키 목록: {list(situation_info.keys())}")
            print(f"      - 이벤트 수: {situation_info.get('event_count', 0)}")
            print(f"      - 날씨 수: {situation_info.get('weather_count', 0)}")
            print(f"      - has_valid_signal: {situation_info.get('has_valid_signal')}")
            print(f"      - summary: {situation_info.get('summary', 'N/A')}")

            # signals 상세 출력
            signals = situation_info.get('signals', [])
            print(f"      - signals 개수: {len(signals)}")
            for i, sig in enumerate(signals[:3], 1):  # 상위 3개만
                print(f"        [{i}] type={sig.get('type')}, signal_type={sig.get('signal_type')}")
                print(f"            description={sig.get('description', 'N/A')[:80]}...")
                print(f"            relevance={sig.get('relevance')}, reason={sig.get('reason', 'N/A')[:60]}...")

            # citations 출력
            citations = situation_info.get('citations', [])
            print(f"      - citations 개수: {len(citations)}")
            for i, cite in enumerate(citations[:2], 1):  # 상위 2개만
                print(f"        [{i}] {cite}")

            # 원본 데이터 샘플
            print(f"      - events 원본 데이터 (키만): {list(situation_info.get('events', {}).keys())}")
            print(f"      - weather 원본 데이터 (키만): {list(situation_info.get('weather', {}).keys())}")

        print(f"   ✓ 상황 시그널: 이벤트={situation_info.get('event_count', 0)}, 날씨={situation_info.get('weather_count', 0)}")
    except Exception as e:
        import traceback
        print(f"   ⚠️  상황 수집 실패: {e}")
        print(f"   🔍 전체 에러 스택:")
        print(traceback.format_exc())
        situation_info = None
    return situation_info


def generate_tactical_card_node(state: SupervisorState) -> SupervisorState:
    """ 상황 전술 카드 생성 (날씨 + 행사 정보 반영)"""
    print("\n[Tactical Card] 상황 전술 카드 생성 중...")

    # 상황 정보 수집 (사용자 쿼리 기반 선택적 수집)
    situation_info = None

    if state.get('target_market_id') and state.get('period_start') and state.get('period_end'):
        situation_info = _collect_situation(state['target_market_id'], state['period_start'], state['period_end'],
                                            state.get('user_query', ''), state.get('collect_mode', 'weather_only'))
    else:
        print("[DEBUG] 상황 정보 수집 조건 불충족 - target_market_id, period_start, period_end 중 하나 이상 누락")

    state['situation_context'] = situation_info
    ctx = build_analysis_context(state)
    selected = state['selected_strategy']

    # 🔥 사용자 요청 분석
    user_query = state.get('user_query', '')
    has_user_query = user_query and user_query.strip() and user_query != f"Analyze {state.get('target_store_name', '')}"

    # 상황 정보 분석
    has_situation = situation_info and situation_info.get('has_valid_signal')
    has_events = situation_info and situation_info.get('event_count', 0) > 0
    has_weather = situation_info and situation_info.get('weather_count', 0) > 0

    # 상황 정보 포맷팅
    if has_situation:
        situation_summary = situation_info['summary']
        signals_text = "\n".join([
            f"  - **{sig.get('type', 'N/A')}**: {sig.get('description', 'N/A')}"
            for sig in situation_info.get('signals', [])[:5]
        ])
        citations_text = "\n".join([
            f"  - {cite}"
            for cite in situation_info.get('citations', [])[:3]
        ])
    else:
        situation_summary = f"상권={state.get('target_market_id', 'N/A')}, 기간={state.get('period_start')} ~ {state.get('period_end')}"
        signals_text = "상황 정보 없음 - 가맹점 데이터 기반 전략을 우선 고려"
        citations_text = "N/A"

    # 날씨 시그널 수치 (날씨 정보가 있을 때만 프롬프트에 들어간다)
    weather_details = situation_info.get('signals', [{}])[0].get('details', {}) if has_weather else {}

    # 날씨/이벤트/사용자 요청에 따른 문구 분기는 prompt/tactical_card.j2 안에 있다
    prompt = render(
        "tactical_card",
        ctx=ctx,
        selected=selected,
        situation_summary=situation_summary,
        signals_text=signals_text,
        citations_text=citations_text,
        has_events=bool(has_events),
        has_weather=bool(has_weather),
        has_user_query=bool(has_user_query),
        user_query=user_query,
        temp_mean=weather_details.get('temp_mean', 'N/A'),
        pop_mean=weather_details.get('pop_mean', 'N/A'),
    )

    try:
        card = invoke_structured(TacticalCardOutput, prompt, role="tactic", temperature=0.7)
    except Exception as e:
        # 보고서와 같은 이유: 잡 전체를 잃지 않게 전술 카드 자리에 추천 전략과 수집한 상황을 넣는다
        print(f"   ⚠️  전술 카드 생성 실패 - 추천 전략으로 대체: {e}")
        state['tactical_card'] = render("output_fallback", heading="⚡ 상황 전술 카드", what="상황 전술",
                                        selected=selected, recommendation_reason=state.get('recommendation_reason', ''),
                                        situation_summary=situation_summary)
    else:
        state['tactical_card'] = render("tactical_render", card=card, ctx=ctx, selected=selected, situation_summary=situation_summary)
    state['next'] = END
    return state

def generate_content_guide_node(state: SupervisorState) -> SupervisorState:
    """📱 콘텐츠 생성 가이드 (무드보드 포함) - 분석 결과와 추천 전략을 콘텐츠 에이전트에 넘긴다"""
    print("\n[Content Guide] 콘텐츠 생성 가이드 작성 중...")

    from agents.content_agent import content_agent_node

    stp = state['stp_output']
    selected = state['selected_strategy']
    ctx = build_analysis_context(state)

    # 상황 정보: 지역, 기간 입력이 없으면 가게 상권의 앞으로 7일 날씨를 쓴다 (수집하지 않으면 항상 "특이 상황 없음"이다)
    market_id = state.get('target_market_id') or ctx['area']
    if market_id:
        today = date.today()
        state['situation_context'] = _collect_situation(
            market_id,
            state.get('period_start') or today.isoformat(),
            state.get('period_end') or (today + timedelta(days=6)).isoformat(),
            state.get('user_query', ''), 'weather_only')

    # LLM 실패는 content_agent_node 안에서 고정 가이드로 대체된다
    result = content_agent_node({
        "target_store_name": state.get('target_store_name', '가맹점'),
        "industry": stp.store_current_position.industry,
        "analysis_context": ctx,
        "strategy_title": selected.title,
        "positioning_concept": selected.positioning_concept,
        "strategy_4p": selected.strategy_4p,
        "user_query": state.get('user_query', ''),  # 사용자 요청 전달
        "content_channels": state.get('content_channels') or DEFAULT_CONTENT_CHANNELS,  # 🔥 채널 선택 전달
        "situation": state.get('situation_context'),
        "log": []
    })

    content_guide_data = result['content_guide']

    print(f"   ✓ 무드보드: {', '.join(content_guide_data.get('mood_board', []))}")
    print(f"   ✓ 채널: {len(content_guide_data.get('channels', []))}개")

    state['content_guide'] = content_guide_data

    # UI용 텍스트 생성
    mood_board = content_guide_data.get('mood_board', [])
    channels_info = content_guide_data.get('channels', [])

    report_text = f"""# 📱 콘텐츠 생성 가이드

## 🎨 무드보드
{', '.join(mood_board)}

**브랜드 톤앤매너**: {content_guide_data.get('brand_tone', '친근하고 따뜻한')}
**타겟 고객**: {content_guide_data.get('target_audience', '일반 고객')}

## 📊 채널별 전략

"""
    for ch in channels_info:
        report_text += f"""
### {ch['channel_name']}
- **포스팅 형식**: {ch['post_format']}
- **게시 빈도**: {ch['posting_frequency']}
- **최적 시간**: {ch['best_time']}

**시각적 방향**:
{', '.join(ch['visual_direction'])}

**카피 예시**:
{chr(10).join(f"{i+1}. {ex}" for i, ex in enumerate(ch['copy_examples'][:3]))}

**해시태그**:
{' '.join(ch['hashtags'][:10])}

**팁**:
{chr(10).join(f"• {tip}" for tip in ch['content_tips'][:3])}

---
"""

    report_text += f"""
## 🎯 전체 전략
{content_guide_data.get('overall_strategy', '종합 콘텐츠 전략')}

## ⚠️ 금기 사항
{chr(10).join(f"• {item}" for item in content_guide_data.get('do_not_list', []))}
"""

    state['final_report'] = report_text
    state['next'] = END
    return state

# ============================================================================
# 7. Graph Construction
# ============================================================================

def create_market_analysis_team() -> StateGraph:
    """Market Analysis Team 서브그래프"""
    workflow = StateGraph(MarketAnalysisState)

    workflow.add_node("segmentation_agent", segmentation_agent)
    workflow.add_node("targeting_agent", targeting_agent)
    workflow.add_node("positioning_agent", positioning_agent)

    workflow.add_edge(START, "segmentation_agent")
    workflow.add_edge("segmentation_agent", "targeting_agent")
    workflow.add_edge("targeting_agent", "positioning_agent")
    workflow.add_edge("positioning_agent", END)

    return workflow.compile()

def create_strategy_planning_team() -> StateGraph:
    """Strategy Planning Team 서브그래프 (실행 계획 제거)"""
    workflow = StateGraph(StrategyPlanningState)

    workflow.add_node("stp_validation_agent", stp_validation_agent)
    workflow.add_node("strategy_4p_agent", strategy_4p_agent)

    workflow.add_edge(START, "stp_validation_agent")
    workflow.add_edge("stp_validation_agent", "strategy_4p_agent")
    workflow.add_edge("strategy_4p_agent", END)

    return workflow.compile()

def create_super_graph() -> StateGraph:
    """Top-Level 그래프"""
    workflow = StateGraph(SupervisorState)

    market_team = create_market_analysis_team()
    strategy_team = create_strategy_planning_team()

    def run_market_team(s: SupervisorState) -> Dict:
        market_input = {
            "messages": s.get("messages", []),
            "target_store_id": s["target_store_id"],
            "target_store_name": s["target_store_name"],
            "current_agent": "",
            "stp_output": None,
            "store_raw_data": None,
            "next": ""
        }
        result = market_team.invoke(market_input)
        stp = result.get('stp_output')
        # 결과가 비면 supervisor 가 이 팀을 재귀 한도까지 다시 부른다(위치가 없으면 전략 팀에서 AttributeError). 여기서 끝낸다
        if not stp or not stp.store_current_position:
            raise ValueError(f"가맹점 {s['target_store_id']} 의 시장 분석 결과가 없습니다")
        print(f"[Market Team] 완료")
        return {
            "stp_output": result.get('stp_output'),
            "store_raw_data": result.get('store_raw_data')
        }

    def run_strategy_team(s: SupervisorState) -> Dict:
        strategy_input = {
            "messages": s.get("messages", []),
            "user_query": s.get("user_query", ""),  # 🔥 user_query 전달
            "task_type": s["task_type"],
            "stp_output": s["stp_output"],
            "store_raw_data": s.get("store_raw_data"),
            "target_market_id": s.get("target_market_id"),
            "period_start": s.get("period_start"),
            "period_end": s.get("period_end"),
            "current_agent": "",
            "stp_validation_result": None,
            "strategy_cards": [],
            "selected_strategy": None,
            "recommendation_reason": "",
            "execution_plan": "",
            "next": ""
        }
        result = strategy_team.invoke(strategy_input)
        if not result.get('strategy_cards'):  # 시장 팀과 같은 이유: 빈 결과로 supervisor 가 계속 다시 부르지 않게
            raise RuntimeError("전략 카드가 만들어지지 않았습니다")
        print(f"[Strategy Team] 완료 - 카드 {len(result.get('strategy_cards', []))}개")
        return {
            "data_4p_mapped": result.get('data_4p_mapped'),  # 보고서 단계까지 넘긴다
            "strategy_cards": result.get('strategy_cards', []),
            "selected_strategy": result.get('selected_strategy'),
            "recommendation_reason": result.get('recommendation_reason', ''),
            "execution_plan": result.get('execution_plan', '')
        }

    workflow.add_node("supervisor", top_supervisor_node)
    workflow.add_node("market_analysis_team", run_market_team)
    workflow.add_node("strategy_planning_team", run_strategy_team)

    # 🔥 3가지 보고서 생성 노드 추가
    workflow.add_node("generate_comprehensive_report", generate_comprehensive_report_node)
    workflow.add_node("generate_tactical_card", generate_tactical_card_node)
    workflow.add_node("generate_content_guide", generate_content_guide_node)

    workflow.add_edge(START, "supervisor")

    def route(s: SupervisorState) -> str:
        return s['next']

    workflow.add_conditional_edges(
        "supervisor",
        route,
        {
            "market_analysis_team": "market_analysis_team",
            "strategy_planning_team": "strategy_planning_team",
            "generate_comprehensive_report": "generate_comprehensive_report",
            "generate_tactical_card": "generate_tactical_card",
            "generate_content_guide": "generate_content_guide",
            END: END
        }
    )

    workflow.add_edge("market_analysis_team", "supervisor")
    workflow.add_edge("strategy_planning_team", "supervisor")

    # 모든 보고서 노드는 END로
    workflow.add_edge("generate_comprehensive_report", END)
    workflow.add_edge("generate_tactical_card", END)
    workflow.add_edge("generate_content_guide", END)

    # MemorySaver 제거 - Pydantic 모델 직렬화 문제 방지
    return workflow.compile()

# ============================================================================
# 8. Main Execution
# ============================================================================

def run_marketing_system(
    target_store_id: str,
    target_store_name: str,
    task_type: str = "종합_전략_수립",
    user_query: Optional[str] = None,
    target_market_id: Optional[str] = None,
    period_start: Optional[str] = None,
    period_end: Optional[str] = None,
    content_channels: Optional[List[str]] = None,
    collect_mode: str = "weather_only",  # "weather_only" 또는 "event_only"
    progress_callback: Optional[callable] = None  # 진행 상황 콜백: progress_callback(message, stage)
) -> Dict:
    """마케팅 시스템 실행

    progress_callback(message, stage): 팀이 시작하고 끝날 때마다 불린다. stage 는 방금 시작한 단계 키
    (STAGES: market → strategy → output)이고, 단계가 바뀌지 않는 메시지에서는 None 이다.
    """
    start_time = time.time()

    def log_progress(message: str, stage: Optional[str] = None):
        """진행 상황 로그 (콜백 + 콘솔)"""
        print(message)
        if progress_callback:
            progress_callback(message, stage)

    log_progress("=" * 80)
    log_progress(f"🚀 Marketing MultiAgent System V2 (Integrated)")
    log_progress(f"⏰ 시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log_progress("=" * 80)

    # user_query 기본값 설정
    if not user_query:
        user_query = f"Analyze {target_store_name}"

    initial_state = {
        "messages": [HumanMessage(content=f"{target_store_name} 분석 요청")],
        "user_query": user_query,  # 실제 사용자 쿼리 사용
        "target_store_id": target_store_id,
        "target_store_name": target_store_name,
        "task_type": task_type,

        # 상황 전술용
        "target_market_id": target_market_id,
        "period_start": period_start,
        "period_end": period_end,
        "collect_mode": collect_mode,  # 사용자 선택 모드 추가
        "situation_context": None,

        # 콘텐츠 생성용
        "content_channels": content_channels or DEFAULT_CONTENT_CHANNELS,

        # 공통
        "stp_output": None,
        "store_raw_data": None,
        "data_4p_mapped": None,
        "strategy_cards": [],
        "selected_strategy": None,
        "recommendation_reason": "",
        "execution_plan": "",

        # 출력 형태별
        "final_report": "",
        "tactical_card": None,
        "content_guide": None,

        "next": ""
    }

    app = create_super_graph()
    config = {
        "configurable": {"thread_id": f"v2_integrated_{int(time.time())}"},
        "recursion_limit": 50
    }

    # invoke 대신 stream: 노드가 끝날 때마다 updates 가 온다. supervisor 가 고른 next 가 곧 시작할 단계이고,
    # 팀/출력 노드의 update 는 그 단계가 끝났다는 뜻이다. 마지막 values 가 invoke 의 반환값과 같은 최종 상태다
    final_state = initial_state
    for mode, chunk in app.stream(initial_state, config=config, stream_mode=["updates", "values"]):
        if mode == "values":
            final_state = chunk
            continue
        for node, update in chunk.items():
            if node == "supervisor":
                nxt = (update or {}).get("next")
                if nxt in STAGES:
                    log_progress(f"{STAGES[nxt][1]} 시작", STAGES[nxt][0])
            elif node in STAGES:
                log_progress(f"{STAGES[node][1]} 완료")

    elapsed = time.time() - start_time
    print("\n" + "=" * 80)
    print(f"✅ 완료 - 소요시간: {elapsed:.2f}초")
    print("=" * 80)

    result = {
        "task_type": task_type,
        "stp_output": final_state.get('stp_output'),
        "strategy_cards": final_state.get('strategy_cards', []),
        "selected_strategy": final_state.get('selected_strategy'),
        "execution_plan": final_state.get('execution_plan', ''),
        "final_report": final_state.get('final_report', ''),
        "tactical_card": final_state.get('tactical_card'),
        "content_guide": final_state.get('content_guide'),
    }

    print(f"[DEBUG] 🔥 return할 result 키: {list(result.keys())}")

    return result

# ============================================================================
# 9. CLI
# ============================================================================

if __name__ == "__main__":
    import sys

    # 샘플 실행
    loader = PrecomputedPositioningLoader()
    loader.load_all_data()

    # 첫 번째 가맹점 사용
    if not loader.store_positioning.empty:
        sample = loader.store_positioning.iloc[0]
        store_id = sample['가맹점구분번호']
        store_name = sample['가맹점명']
    else:
        store_id = "TEST001"
        store_name = "테스트 가맹점"

    # 🎯 작업 유형 선택
    print("\n" + "=" * 60)
    print("🎯 작업 유형을 선택하세요:")
    print("=" * 60)
    print("1. 종합_전략_수립 (STP + 4P + 전략 카드)")
    print("2. 상황_전술_제안 (날씨 + 이벤트 기반 전술)")
    print("3. 콘텐츠_생성_가이드 (SNS 무드보드 + 채널별 가이드)")
    print("=" * 60)

    choice = input("\n선택 (1-3, 기본값=1): ").strip() or "1"

    task_type_map = {
        "1": "종합_전략_수립",
        "2": "상황_전술_제안",
        "3": "콘텐츠_생성_가이드"
    }

    task_type = task_type_map.get(choice, "종합_전략_수립")
    print(f"\n✅ 선택된 작업: {task_type}\n")

    # 상황 전술용 추가 입력
    target_market_id = None
    period_start = None
    period_end = None
    content_channels = None
    collect_mode = "weather_only"  # 기본값

    if task_type == "상황_전술_제안":
        print("\n" + "=" * 60)
        print("🌤️ 상황 분석 모드를 선택하세요:")
        print("=" * 60)
        print("1. 날씨 기반 (weather_only)")
        print("2. 이벤트 기반 (event_only)")
        print("=" * 60)

        mode_choice = input("\n선택 (1-2, 기본값=1): ").strip() or "1"
        collect_mode = "weather_only" if mode_choice == "1" else "event_only"
        mode_display = "🌤️ 날씨 기반" if collect_mode == "weather_only" else "📅 이벤트 기반"
        print(f"\n✅ 선택된 모드: {mode_display}\n")

        target_market_id = input("📍 상권 ID (예: 강남, 기본값=성수동): ").strip() or "성수동"
        period_start = input("📅 시작일 (YYYY-MM-DD, 기본값=오늘): ").strip() or str(date.today())
        period_end = input("📅 종료일 (YYYY-MM-DD, 기본값=+7일): ").strip() or str(date.today() + timedelta(days=7))

    elif task_type == "콘텐츠_생성_가이드":
        channels_input = input("📱 채널 (쉼표 구분, 기본값=Instagram,Naver Blog): ").strip()
        if channels_input:
            content_channels = [ch.strip() for ch in channels_input.split(",")]
        else:
            content_channels = ["Instagram", "Naver Blog"]

    # 🔥 사용자 요청 입력 추가
    print("\n" + "=" * 60)
    user_query = input("💬 사용자 요청 (선택, 예: 20대 여성 타겟 가성비 전략): ").strip() or None
    if user_query:
        print(f"✅ user_query 입력됨: '{user_query}'")
    else:
        print(f"ℹ️ user_query 미입력 (기본 분석 모드)")
    print("=" * 60 + "\n")

    # 실행
    result = run_marketing_system(
        target_store_id=store_id,
        target_store_name=store_name,
        task_type=task_type,
        user_query=user_query,
        target_market_id=target_market_id,
        period_start=period_start,
        period_end=period_end,
        content_channels=content_channels,
        collect_mode=collect_mode  # 🔥 날씨/이벤트 모드 전달
    )

    print(f"\n📊 결과:")
    print(f"- 작업 유형: {result['task_type']}")

    # 🔥 user_query 검증 출력
    if user_query:
        print(f"\n{'=' * 60}")
        print(f"🔍 user_query 검증: '{user_query}'")
        print(f"{'=' * 60}")

    if task_type == "종합_전략_수립":
        print(f"- 전략 카드 수: {len(result['strategy_cards'])}")
        if result['selected_strategy']:
            print(f"- 선택된 전략: {result['selected_strategy'].title}")
            print(f"- 우선순위: {result['selected_strategy'].priority}")

            # 🔥 user_query 반영 여부 확인
            if user_query:
                print(f"\n📋 전략 카드 제목 확인 (user_query 반영 여부):")
                for i, card in enumerate(result['strategy_cards'], 1):
                    print(f"  {i}. {card.title}")

        print(f"\n{result['final_report']}")

    elif task_type == "상황_전술_제안":
        print(f"\n{result.get('tactical_card', '전술 카드 없음')}")

    elif task_type == "콘텐츠_생성_가이드":
        content_guide = result.get('content_guide', {})
        if content_guide:
            print(f"\n🎨 무드보드 (한글): {', '.join(content_guide.get('mood_board', []))}")
            print(f"🎨 무드보드 (영어): {', '.join(content_guide.get('mood_board_en', []))}")
            print(f"🎭 톤앤매너: {content_guide.get('brand_tone', 'N/A')}")
            print(f"📺 채널 수: {len(content_guide.get('channels', []))}")

            # 🔥 user_query 반영 여부 확인
            if user_query:
                print(f"\n📋 타겟 오디언스 확인 (user_query 반영 여부):")
                print(f"  {content_guide.get('target_audience', 'N/A')}")

        print(f"\n{result.get('final_report', '보고서 없음')}")
