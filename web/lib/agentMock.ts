// 목업 버전에 채우는 가짜 값. 화면 구성만 보여 주려는 것이라 실제 분석 결과가 아니다.
import type { Result, StrategyCard } from './agent';

const cards: StrategyCard[] = [
  { title: '평일 점심 단골 만들기', positioning_concept: '근처 직장인이 주 2회 들르는 빠르고 든든한 점심집으로 자리 잡아요.',
    strategy_4p: { product: '10분 안에 나오는 점심 세트 2종', price: '세트 9,900원, 5회 방문 시 1회 무료', place: '11시 30분 ~ 13시 30분 포장 전용 창구', promotion: '건물 엘리베이터 게시판과 네이버 플레이스 소식' },
    expected_outcome: '평일 점심 매출 약 15% 증가 (목업 수치)', priority: 'high', data_evidence: ['평일 점심 매출 비중 41% (목업 수치)', '30~40대 직장인 손님 비중 52% (목업 수치)', '재방문율이 같은 업종 평균보다 8%p 낮음 (목업 수치)'] },
  { title: '주말 가족 손님 늘리기', positioning_concept: '주말에는 아이와 함께 오기 편한 동네 식당으로 보여 줘요.',
    strategy_4p: { product: '어린이 메뉴와 2~3인 나눔 세트', price: '가족 세트 10% 할인', place: '유아 의자와 넓은 좌석 2곳 확보', promotion: '동네 맘카페 후기 이벤트' },
    expected_outcome: '주말 객단가 약 10% 증가 (목업 수치)', priority: 'medium', data_evidence: ['주말 매출 비중 22% (목업 수치)', '거주 인구 중 30~40대 가구 비중이 높음 (목업 수치)'] },
  { title: '저녁 포장과 배달 강화', positioning_concept: '퇴근길에 들고 가기 좋은 저녁 한 끼로 알려요.',
    strategy_4p: { product: '포장 전용 저녁 도시락', price: '포장 시 1,000원 할인', place: '배달 앱 2곳 입점', promotion: '저녁 6시 인스타그램 스토리 알림' },
    expected_outcome: '저녁 시간대 주문 건수 약 12% 증가 (목업 수치)', priority: 'low', data_evidence: ['배달 매출 비중 9% (목업 수치)', '저녁 유동인구가 점심의 70% 수준 (목업 수치)'] },
];

export const MOCK: Result = {
  stp_output: {
    cluster_profiles: [
      { cluster_name: '직장인 점심형', characteristics: '평일 점심 매출이 크고 회전이 빨라요', store_count: 48, pc1_mean: 1.4, pc2_mean: 0.6 },
      { cluster_name: '동네 단골형', characteristics: '재방문이 많고 매출이 고르게 나와요', store_count: 73, pc1_mean: -0.8, pc2_mean: 1.1 },
      { cluster_name: '주말 나들이형', characteristics: '주말과 저녁에 손님이 몰려요', store_count: 31, pc1_mean: -1.2, pc2_mean: -1.0 },
      { cluster_name: '배달 중심형', characteristics: '배달 비중이 높고 객단가가 낮아요', store_count: 22, pc1_mean: 1.0, pc2_mean: -1.3 },
    ],
    pc_axis_interpretation: { PC1: { interpretation: '오른쪽일수록 평일 낮 손님이 많아요' }, PC2: { interpretation: '위쪽일수록 단골이 많아요' } },
    store_current_position: { cluster_name: '직장인 점심형', pc1_score: 0.9, pc2_score: 0.1 },
  },
  strategy_cards: cards,
  selected_strategy: cards[0],
  final_report: `## 요약
평일 점심 손님은 많지만 다시 오는 비율이 낮아요. **점심 단골 만들기**를 먼저 실행하길 권해요. (목업 문구)

## 실행 계획
- 1주차: 점심 세트 2종 확정, 포장 창구 안내문 부착
- 2주차: 방문 도장 쿠폰 시작, 네이버 플레이스 소식 등록
- 4주차: 재방문율과 점심 매출 확인 후 세트 조정

## 확인할 숫자
- 평일 점심 매출, 재방문율, 포장 주문 건수`,
  tactical_card: `## 이번 주 상황
토요일과 일요일에 비 예보가 있어요. 근처에서 열리는 행사는 없어요. (목업 문구)

## 이번 주 할 일
- 금요일: 비 오는 날 포장 1,000원 할인 안내를 네이버 플레이스에 등록
- 토요일: 따뜻한 국물 메뉴를 입구 메뉴판 맨 위로
- 일요일: 배달 앱 대표 사진을 국물 메뉴로 교체

## 주의할 점
- 비가 오면 점심보다 저녁 주문이 늘어요. 저녁 재료를 넉넉히 준비해 주세요.`,
  content_guide: {
    target_audience: '근처에서 일하는 30~40대 직장인, 점심을 빨리 해결하고 싶은 손님',
    brand_tone: ['담백하게', '친근하게', '짧게'],
    mood_board: ['따뜻한 점심 한 상', '김이 오르는 국물', '나무 식탁', '포장 도시락', '밝은 가게 입구'],
    mood_board_en: ['warm lunch table', 'steaming soup', 'wooden table', 'lunch box', 'bright restaurant entrance'],
    overall_strategy: '점심 메뉴를 매일 같은 시간에 한 장씩 올려, 점심 고민을 할 때 먼저 떠오르는 가게가 돼요. (목업 문구)',
    do_not_list: ['과장된 할인 문구', '보정이 심한 음식 사진', '하루에 3번 넘게 올리기'],
    channels: [
      { channel_name: '인스타그램', post_format: '사진 1장과 짧은 글', visual_direction: ['자연광', '위에서 찍은 한 상'], copy_examples: ['오늘 점심은 10분이면 충분해요.', '비 오는 날엔 따뜻한 국물 한 그릇.'],
        hashtags: ['점심맛집', '직장인점심', '오늘의메뉴'], posting_frequency: '주 4회', best_time: '오전 11시', content_tips: ['메뉴 이름과 가격을 첫 줄에 적어요', '사진은 한 가지 메뉴만 크게 담아요'] },
      { channel_name: '네이버 플레이스', post_format: '소식과 쿠폰', visual_direction: ['메뉴판 사진', '가게 입구'], copy_examples: ['점심 세트 9,900원, 5번 오면 1번 무료예요.'],
        hashtags: ['점심세트', '포장할인'], posting_frequency: '주 1회', best_time: '월요일 오전 10시', content_tips: ['영업시간과 포장 가능 여부를 맨 위에 적어요'] },
    ],
  },
};
