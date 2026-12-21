# 🤖장사친구 마케팅 에이전트| Marketing MultiAgent System

> Google Gemini와 LangGraph를 활용한 소상공인을 위한 자율 마케팅 전략 수립 및 콘텐츠 생성 시스템

</br>

## 📌 프로젝트 개요

* **프로젝트명 :** 장사친구 마케팅 에이전트
* **개발기간 :** 2025.09.24 ~ 2025.10.24
* **팀원 구성 :** 총 4명
* **🚀 서비스 주소 :** [[장사친구 웹 서비스]](https://jangsa-chingu.vercel.app/)
* **🚀 시 영상 :** [[장사친구 DEMO 영상]](https://drive.google.com/file/d/1bsUNhFdk7m87NShl9JwmMzT60YL3DZtg/view?usp=drive_link)
* **🏆 발표자료 (pdf):** [[AI데이터활용분야_장사친구팀_발표자료]](https://github.com/shashamalone/2025_shcard_bigcontest/blob/main/발표자료_AI데이터활용분야_장사친구팀.pdf)
* **🤖 핵심 모델 :** Google Gemini 3.5 flash
* **🛠️ 주요 기술 :** LangGraph, FastAPI, Next.js, Tavily API, Open-Meteo

</br>

## 🎯 프로젝트 배경 및 목표

* **배경 :** 소상공인은 마케팅 인력·예산 부족으로 시장 분석부터 콘텐츠 제작까지 혼자 감당하는 구조
* **해결 :** Top-Level Supervisor가 요청을 분석해 3가지 워크플로우로 라우팅하는 멀티 에이전트 시스템 개발
* **목표 3가지**
    1. 시장 분석 자동화
    2. 상황별 맞춤 전술 즉각 제안
    3. 채널별 콘텐츠 초안 생성

</br>

## 🔧 리팩토링 변경 사항 (Streamlit → 웹 서비스)

### 1. 화면 : Streamlit → Next.js 웹 서비스
* Streamlit 단일 앱 → **Next.js 정적 웹앱(`web/`) + FastAPI 상담 API(`api/`)** 로 분리
* 화면 3개로 재구성

| 화면 | 경로 | 내용 |
|---|---|---|
| 온보딩 | `/welcome/` | 서비스 소개, 가게 선택 |
| 가게 성적표 | `/` | 매출·고객·상권 대시보드. 사전 계산 JSON만 읽어 서버 없이 동작 |
| AI 마케팅 상담 | `/agent/` | 상담 API 호출 → 전략·전술·콘텐츠 결과 표시 |

* 배포 : 화면은 Vercel, 상담 API는 Render
* 디자인 시스템(`doc/design/`) 적용, 로고·탭 아이콘 추가
* 기존 Streamlit 화면은 `streamlit/` 에 이전 버전으로 보존

### 2. 에이전트 : 프롬프트·LLM 호출 구조 정리
* **프롬프트 분리 :** 코드 안 문자열 → `agent/prompt/*.j2` (Jinja2 템플릿) 로 이동
    - 문구 수정은 `.j2` 파일에서만 함, 코드는 값과 플래그만 전달
    - 분기(사용자 요청 유무, 날씨/이벤트)는 템플릿 안 `{% if %}` 로 처리
    - 변수 누락 시 빈칸 대신 에러 발생 (`StrictUndefined`)
    - 점검 : `python agent/prompt/test_prompts.py`, `python agent/test_graph.py`(가짜 LLM 으로 그래프 실행 순서와 진행 알림 확인)
* **LLM 호출 일원화 :** `agent/llm.py` 의 `invoke_structured()` 한 곳으로 통합
    - 자유 텍스트 대신 Pydantic 스키마 객체로 응답 수신 (구조화 출력)
    - 스키마에 맞는 답이 없으면 예외 발생
* **출력 형식 :** 전략 카드는 스키마(구조화 출력), 보고서·상황 전술 본문은 모델이 쓴 긴 마크다운(`invoke_text()`). 화면은 `web/lib/md.ts` 로 표까지 그림
* **메인 시스템 정리 :** `marketing_multiagent_system_final.py` → `agents/marketing_system.py` (약 1,000줄 감소)
* **데이터 로딩 :** `agent/data_store.py` 로 통합, parquet 사용

> ⚠️ 에이전트 구조는 현재 개편 진행 중. 아래 구조도는 현 코드 기준이며 변경될 수 있음

</br>

## 🏗️ 시스템 아키텍처 (System Architecture)

### 1. 서비스 구조 (Service Architecture)

```mermaid
graph LR
    U[👤 사장님] --> W[🖥️ Next.js 웹앱<br/>Vercel · web/]
    W -->|사전 계산 JSON| D[📊 가게 성적표]
    W -->|HTTP · 잡 방식| A[⚙️ FastAPI 상담 API<br/>Render · api/]
    A --> G[🤖 LangGraph 에이전트<br/>agent/]
    G --> L[Gemini 3.5 flash]
    G --> T[Tavily · Open-Meteo]

    classDef main   fill:#1f2937,stroke:#9ca3af,stroke-width:1px,color:#f9fafb;
    classDef team   fill:#0f766e,stroke:#e5e7eb,stroke-width:1px,color:#ecfeff;
    classDef step   fill:#0369a1,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;
    classDef output fill:#15803d,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;

    class U main;
    class W,A team;
    class G,L,T step;
    class D output;
```

* 화면은 정적 사이트라 서버 없음
* AI 마케팅 상담만 백엔드 필요
* 상담 1회에 1분~2분 30초 소요 → 화면은 잡(job) 시작 후 3초마다 상태 조회

### 2. 전체 워크플로우 (High-Level Workflow)
<img width="1280" width="100%" alt="Agent_최종" src="./doc/images/Total_Structure.png" />

### 3. 에이전트 및 역할 (Agents & Roles)

#### 최상위 Supervisor

* **Top-Level Supervisor:** [사용자의 '작업 유형'에 따라 적절한 팀으로 라우팅하는 메인 컨트롤러]

```

사용자 입력
│
├─ 가맹점 선택
├─ 작업 유형 선택 (종합/상황/콘텐츠)
└─ 추가 정보 (상황/채널)
│
▼
Top-Level Supervisor (라우팅)
│
├─ [종합] → Analysis Team → Strategy Team → 보고서
├─ [상황] → Analysis Team → Strategy Team → Situation Agent → 전술
└─ [콘텐츠] → Analysis Team → Strategy Team → Content Agent → 가이드

```

* 자유 입력은 `POST /intent` 가 작업 유형(strategy, tactic, content)으로 분류
* 팀 실행 후 매번 Supervisor로 복귀 → 다음 단계 결정

#### 분석팀(Analysis Team)
* **Analysis Team:** [종합 전략 수립 :  시장과 환경을 분석]
- **STP 분석 (PCA 분석 + KNN 군집)**
    - **Segmentation**: 시장 군집(Cluster)별 특징 정의 + 가중치 기반 축 해석
    - **Targeting**: 타겟 군집(Cluster) 선정 및 가맹점의 현재 포지션{PC1, PC2} 좌표
    - **Positioning**: 매트릭스 상 빈 포지션(White Space)좌표 및 인근 경쟁사 군집 정보 => 최종 타겟 포지션 제안

```mermaid
graph LR
    A[Supervisor] --> B[📊 Analysis Team]

    %% Analysis Team 내부 STP 플로우
    subgraph STP 분석 프로세스
        direction LR
        S[Segmentation<br/>PCA + KNN 군집] --> T[Targeting<br/>타겟 선정 및 현 포지션 파악]
        T --> P[Positioning<br/>White Space 탐지 및 경쟁사 분석]
        P --> F[✅ 최종 타겟 포지션 제안 : 📄 STP 진단 리포트]
    end

    %% 분석팀에서 STP 프로세스 진입
    B --> S
    %% 리포트가 Strategy Team으로 전달
    F --> G[ Strategy Team]

    %% 스타일 정의
    classDef main    fill:#1f2937,stroke:#9ca3af,stroke-width:1px,color:#f9fafb;
    classDef team    fill:#0f766e,stroke:#e5e7eb,stroke-width:1px,color:#ecfeff;
    classDef step    fill:#0369a1,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;
    classDef output  fill:#15803d,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;

    class A,G main;
    class B team;
    class S,T,P step;
    class F output;
```

#### 전략팀(Strategy Team)
* **Strategy Team:** [분석된 데이터를 기반으로 실제 4P 전략 및 전술 카드 생성]
    - STP 검증 → 4P 전략 카드 3장 생성 → 추천 카드 1장과 추천 이유 선정
    - 카드마다 근거 지표(`지표명 값`) 2~5개 명시

```mermaid
graph LR
    A[Supervisor] --> B[Analysis Team]
    B --> C[Strategy Team]

    %% Strategy Team 내부 전략 설계 플로우
    subgraph Strategy_Flow
        direction LR
        SA[🧭 Strategy Agent<br/>STP 기반 전략 설계] --> V[🏹 Targeting 검증<br/>핵심 니즈·고객 구조 점검]
        V --> POS[♟️ Positioning 정의<br/>빈 포지션 : PC1·PC2 분석·컨셉 확정]
        POS --> STP4P[🗂️ STP 리포트 → 4P 전략화]

        STP4P --> P1[Product<br/>포지션 맞춤 시그니처 메뉴 제안<br/>웹검색 기반]
        STP4P --> P2[Price<br/>포지션 수준에 맞는 가격 책정]
        STP4P --> P3[Place<br/>DLV_SAA_RAT 기반 유통·배달 전략]
        STP4P --> P4[Promotion<br/>재방문율·연령대 기준 콘텐츠 가이드]
    end

    %% Strategy Team 진입
    C --> SA

    %% 4P 전략이 최종 리포트로 수렴
    P1 --> D[📑 Final Report]
    P2 --> D
    P3 --> D
    P4 --> D

    %% 스타일 정의 (옵션)
    classDef main   fill:#1f2937,stroke:#9ca3af,stroke-width:1px,color:#f9fafb;
    classDef team   fill:#0f766e,stroke:#e5e7eb,stroke-width:1px,color:#ecfeff;
    classDef agent  fill:#312e81,stroke:#e5e7eb,stroke-width:0.8px,color:#e0e7ff;
    classDef step   fill:#0369a1,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;
    classDef fourp  fill:#92400e,stroke:#e5e7eb,stroke-width:0.8px,color:#fffbeb;
    classDef output fill:#15803d,stroke-width:0.8px,stroke:#e5e7eb,color:#f9fafb;

    class A,B,C main;
    class SA agent;
    class V,POS,STP4P step;
    class P1,P2,P3,P4 fourp;
    class D output;

```
* **Situation Agent:** [상황 전술 제안 : Tavily, Weather API 등 Tool을 사용하여 이벤트/날씨 등 특정 상황에 집중하여 기회 요소를 도출]

```mermaid
graph LR
    A[Supervisor] --> B[Analysis Team]
    B --> C[Strategy Team]

    C --> SA[🧭 Strategy Agent<br/>STP 기반 4P 전략 설계]
    SA --> STP4P[🗂️ 4P 전략 카드<br/>Product·Price·Place·Promotion]

    %% 사용자 요청: 상황 전술 제안
    STP4P --> SIT[🌦️ Situation Agent<br/>상황 전술 제안 요청 시 작동<br/>Tavily·Weather API 등 Tool 사용]

    SIT --> SP[📘 Situation Playbook<br/>이벤트·날씨 기반 전술 카드]
%% 스타일 정의
    classDef agent fill:#312e81,stroke:#e5e7eb,stroke-width:0.8px,color:#e0e7ff;
    classDef main  fill:#1f2937,stroke:#9ca3af,stroke-width:1px,color:#f9fafb;
    classDef node  fill:#0369a1,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;
    classDef output fill:#15803d,stroke-width:0.8px,stroke:#e5e7eb,color:#f9fafb;

    class A,B,C main;
    class SA,SIT agent;
    class STP4P node;
    class SP output;

```
* **Content Agent:** [콘텐츠 생성 가이드 :  확정된 전략을 바탕으로 SNS 채널별 콘텐츠 가이드 및 카피 생성]
```mermaid
graph LR
    A[Supervisor] --> B[Analysis Team]
    B --> C[Strategy Team]

    C --> SA[🧭 Strategy Agent<br/>STP 기반 4P 전략 설계]
    SA --> STP4P[🗂️ 4P 전략 카드<br/>Product·Price·Place·Promotion]

    %% 사용자 요청: 콘텐츠 생성 가이드
    STP4P --> CON[📣 Content Agent<br/>콘텐츠 생성 가이드 요청 시 작동<br/>SNS 채널별 전략 반영]

    CON --> CG[📝 Content Guide<br/>채널별 콘텐츠·카피 가이드]

 %% 스타일 정의
    classDef agent fill:#312e81,stroke:#e5e7eb,stroke-width:0.8px,color:#e0e7ff;
    classDef main  fill:#1f2937,stroke:#9ca3af,stroke-width:1px,color:#f9fafb;
    classDef node  fill:#0369a1,stroke:#e5e7eb,stroke-width:0.8px,color:#f9fafb;
    classDef output fill:#15803d,stroke-width:0.8px,stroke:#e5e7eb,color:#f9fafb;

    class A,B,C main;
    class SA,CON agent;
    class STP4P node;
    class CG output;

```
</br>

## ⚙️ 핵심 기능 및 결과물 (Capabilities & Results)

### 1. 종합_전략_수립 📊
* **Input:** 가맹점 ID, (선택) 사용자 요청
* **Process:** Analysis Team이 STP 분석 → Strategy Team이 4P 전략 카드 3장 생성·추천
* **Output:** 종합 컨설팅 보고서
    - 요약 (3문장 이내)
    - 핵심 진단 3~5개 (항목마다 지표와 값 포함)
    - STP 해석 (시장 내 위치가 가게에 뜻하는 바)
    - 추천 전략 4P (Product·Price·Place·Promotion)
    - 대안 카드별 선택 시점
    - 실행 계획 4~6단계 (액션·시기·KPI)
    - 주의할 점 2~3개

### 2. 상황_전술_제안 ⚡
* **Input:** 가맹점 ID, 기간, 수집 방식(날씨 또는 이벤트), (선택) 사용자 요청
* **Process:** Situation Agent가 날씨(Open-Meteo)·주변 행사(Tavily) 수집 → 전략과 결합해 전술 도출
* **Output:** 전술 카드
    - 전술 한 줄 요약
    - 즉시 실행 액션 3개 (방법, 근거 지표, 상황 연결, 기대 효과, 예산 만원 단위)
    - 기대 효과 (매출·신규 고객·재방문)

### 3. 콘텐츠_생성_가이드 📱
* **Input:** 가맹점 ID, 타겟 채널 (기본 Instagram, Naver Blog)
* **Process:** Content Agent가 확정 전략을 채널별 가이드로 변환
* **Output:** 채널별 콘텐츠 가이드 (카피, 해시태그, 이미지 가이드) + 무드보드 사진(Pexels)

</br>

## 🚀 실행 방법 (Getting Started)

### 1. 환경 설정 (Setup)

1.  **Repository 클론**
    ```bash
    git clone https://github.com/shashamalone/2025_shcard_bigcontest.git
    cd 2025_shcard_bigcontest
    ```
2.  **필요한 패키지 설치**
    ```bash
    pip install -r requirements.txt -r api/requirements.txt
    ```
3.  **.env 파일 생성 (API 키 설정)**
    ```bash
    cp .env.sample .env   # 실제 키 입력. .env 는 커밋 금지
    ```

| 환경변수 | 필수 | 용도 |
|---|---|---|
| `GOOGLE_API_KEY` | 필수 | Gemini 호출 |
| `TAVILY_API_KEY` | 필수 | 주변 행사·이벤트 검색 |
| `PEXELS_API_KEY` | 선택 | 무드보드 이미지 |
| `DATA_BASE_URL`, `DATA_TOKEN` | 배포 시 | 데이터(Hugging Face) 주소와 읽기 토큰 |
| `ALLOWED_ORIGINS` | 배포 시 | 화면 주소 (쉼표 구분, 기본 `http://localhost:3000`) |
| `ALLOWED_ORIGIN_REGEX` | 선택 | 허용할 화면 주소 정규식 (기본: `jangsa-chingu` Vercel 대표 주소와 배포별 주소) |
| `MAX_JOBS` | 선택 | 동시 상담 수 (기본 2) |

### 2. AI 마케팅 상담 API (FastAPI, `api/`)

```bash
# 저장소 루트에서 실행
uvicorn api.main:app --port 8000

# 가짜 에이전트로 API 시험 (키 없이 실행)
python -m api.test_api
```

| 경로 | 하는 일 |
|---|---|
| `GET /healthz` | 살아 있는지 확인 |
| `GET /stores` | 상담 가능한 가맹점 목록 |
| `POST /intent` | 자유 입력을 상담 종류(strategy, tactic, content)로 분류 |
| `POST /marketing/run` | 상담 시작, `{job_id}` 반환 |
| `GET /marketing/jobs/{id}` | 진행 상태와 결과 |
| `GET /images?keyword=` | 무드보드 사진(Pexels) |

* 잡은 메모리에만 저장 → 서버 재시작 시 사라짐

### 3. 웹 화면 (Next.js, `web/`)

```bash
cd web && npm install
NEXT_PUBLIC_AGENT_API=http://localhost:8000 npm run dev   # http://localhost:3000
```

* `NEXT_PUBLIC_AGENT_API` 비어 있으면 AI 마케팅 상담 화면은 "준비 중" 표시
* 이 값은 빌드 시 코드에 포함 → 변경 시 재빌드 필요
* `web/public/design/` 은 `doc/design/` 복사본 → 직접 수정 금지, 원본 변경 시 재복사
* 가게 성적표 수치 재계산 (약 4분) : `python scripts/build_dashboard_json.py`

### 4. 배포

| 대상 | 위치 | 방법 |
|---|---|---|
| 웹 화면 | Vercel (`jangsa-chingu`) | `cd web && vercel --prod` |
| 상담 API | Render | 백엔드 코드 수정 시 Render에서 재배포 |

* 배포용 백엔드 주소 : `web/.env.production` 의 `NEXT_PUBLIC_AGENT_API`
* 배포 순서 : 상담 API 를 먼저, 웹 화면을 나중에. 진행 단계(`stage`)를 주지 않는 이전 API 에 새 화면이 붙으면 상담 중 내내 세 단계가 '대기'로 보인다

### 5. Streamlit UI (이전 버전, 선택 사항)

```bash
python -m streamlit run streamlit/app.py   # http://localhost:8501
```

</br>

## 📂 파일 구조 (File Structure)

```
/project
│
├── agent/                                # 에이전트 코드
│   ├── agents/
│   │   ├── marketing_system.py           # 메인 시스템 (Super Graph)
│   │   ├── situation_agent.py            # Situation Agent
│   │   └── content_agent.py              # Content Agent
│   ├── prompt/                           # LLM 프롬프트 템플릿 (*.j2, Jinja2) + 로더 render()
│   ├── tools/
│   │   ├── tavily_events.py              # 이벤트 수집 Tool
│   │   └── weather_signals.py            # 날씨 분석 Tool
│   ├── llm.py                            # Gemini 호출 (구조화 출력)
│   ├── data_store.py                     # parquet 데이터 로딩
│   └── data_mapper_for_4p.py             # 4P 전략용 데이터 매핑
│
├── api/                                  # FastAPI 상담 API
├── web/                                  # Next.js 웹 화면 (Vercel 배포)
│   ├── app/                              # 화면 (/, /welcome, /agent)
│   ├── components/, lib/                 # 공용 컴포넌트, API·데이터 호출
│   └── public/                           # 대시보드 JSON, 디자인 시스템, 로고
│
├── streamlit/                            # Streamlit 화면 (이전 버전)
├── data_analysis/                        # 상권분석·폐업위험 전처리 파이프라인
├── modeling/                             # 세그먼트 분석 노트북
├── scripts/                              # 대시보드 JSON 계산, CSV→parquet 변환
├── doc/                                  # 데이터 설명, 디자인 시스템, 구조 문서
└── output/architecture/                  # 에이전트 구조도 (puml, pptx)
```

</br>

## 🧑‍💻 개발 환경 및 기술 스택

### AI / Core

<p>
  <img src="https://img.shields.io/badge/Gemini_3.5_Flash-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini 3.5 Flash" />
  <img src="https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" alt="LangGraph" />
  <img src="https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" alt="LangChain" />
  <img src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white" alt="Pydantic" />
  <img src="https://img.shields.io/badge/Jinja2-B41717?style=for-the-badge&logo=jinja&logoColor=white" alt="Jinja2" />
  <img src="https://img.shields.io/badge/Tavily_API-5A3FC0?style=for-the-badge" alt="Tavily API" />
  <img src="https://img.shields.io/badge/Open--Meteo-FF8800?style=for-the-badge" alt="Open-Meteo" />
  <img src="https://img.shields.io/badge/Pexels-05A081?style=for-the-badge&logo=pexels&logoColor=white" alt="Pexels" />
</p>

### Backend

<p>
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white" alt="pandas" />
  <img src="https://img.shields.io/badge/PyArrow_(parquet)-D22128?style=for-the-badge&logo=apache&logoColor=white" alt="PyArrow (parquet)" />
</p>

### Frontend (UI)

<p>
  <img src="https://img.shields.io/badge/Next.js_15-000000?style=for-the-badge&logo=nextdotjs&logoColor=white" alt="Next.js 15" />
  <img src="https://img.shields.io/badge/React_19-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white" alt="Plotly" />
  <img src="https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit" /> (이전 버전)
</p>

### Deploy / Management Tool

<p>
  <img src="https://img.shields.io/badge/Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white" alt="Vercel" />
  <img src="https://img.shields.io/badge/Render-46E3B7?style=for-the-badge&logo=render&logoColor=black" alt="Render" />
  <img src="https://img.shields.io/badge/Hugging_Face-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black" alt="Hugging Face" />
  <img src="https://img.shields.io/badge/Git-F05032?style=for-the-badge&logo=git&logoColor=white" alt="Git" />
  <img src="https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub" />
</p>

</br>

---

## 📈 성능

### 응답 시간

- **상담 1회**: 1분 ~ 2분 30초
- **가게 성적표**: 사전 계산 JSON 사용 → 서버 호출 없음

### 최적화

1. **잡(job) 방식**: 상담 시작 즉시 `job_id` 반환, 화면은 3초마다 조회
2. **동시 실행 제한**: `MAX_JOBS` (기본 2)
3. **사전 계산**: 대시보드 수치를 미리 JSON으로 계산
4. **데이터 경량화**: parquet 로딩, 필수 컬럼만 사용
5. **구조화 출력**: 스키마 고정으로 응답 파싱 실패 방지

---

## 😎 팀원 소개

| [AI Engineer/기획] | [AI Engineer] | [Data Analyst] | [기획/PM] |
| :---: | :---: | :---: | :---: |
| <img src="https://avatars.githubusercontent.com/shashamalone" width="150px;" alt=""> | <img src="https://avatars.githubusercontent.com/SeoyeongKim12" width="150px;" alt=""> | <img src="https://avatars.githubusercontent.com/keyong2523" width="150px;" alt=""> | <img src="https://avatars.githubusercontent.com/ryejinn" width="150px;" alt=""> |
| [김이정](https://github.com/shashamalone) | [김서영](https://github.com/SeoyeongKim12) | [이은경](https://github.com/keyong2523) | [안례진](https://github.com/ryejinn) |
