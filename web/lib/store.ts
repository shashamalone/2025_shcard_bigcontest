// 온보딩에서 고른 "내 가게". 두 화면(가게 성적표, AI 상담)은 이 가게만 보여 준다.
// 저장은 브라우저 localStorage. 막혀 있으면(사생활 보호 창 등) 기본 가맹점으로 동작한다.
import type { StoreIndex } from './data';

// shortcut: 예시 화면이 가게마다 달라지지 않게 체험용 1곳만 고를 수 있다, 전체를 열 때는 SELECTABLE 을 null 로 바꾼다
export const SAMPLE_STORE_ID = 'FCE9599321'; // 가가** · 일식당 · 성수 (성적표 차트가 모두 채워진 가게)
export const SELECTABLE: string[] | null = [SAMPLE_STORE_ID];
export const canPick = (id: string) => !SELECTABLE || SELECTABLE.includes(id);

const KEY = 'jc.store';
const VERIFIED = 'jc.verified';
export function savedStore(): string | null { try { return localStorage.getItem(KEY); } catch { return null; } }
export function saveStore(id: string) { try { localStorage.setItem(KEY, id); } catch { /* 저장이 막혀도 화면은 기본 가맹점으로 열린다 */ } }
export function setVerified() { try { localStorage.setItem(VERIFIED, '1'); } catch { /* 위와 같음 */ } }

// 두 화면이 쓸 가게: 저장값이 목록에 있으면 그 가게, 없으면 null(온보딩으로 보낸다)
export function myStore(list: StoreIndex[]): string | null {
  const id = savedStore();
  return id && list.some(s => s.id === id) ? id : null;
}
export const goWelcome = () => location.replace('/welcome/');

// 가맹점명 초성 묶음. 이름이 '(오*******' 처럼 가려져 있어 기호는 건너뛰고 첫 글자를 본다.
export const GROUPS = ['ㄱ~ㄷ', 'ㄹ~ㅂ', 'ㅅ~ㅈ', 'ㅊ~ㅎ', 'A~Z · 숫자 · 기타'];
// 초성 19개(ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ) → 묶음 번호. 쌍자음은 기본 자음 묶음에 넣는다.
const CHO_GROUP = [0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3];
export function groupOf(name: string): number {
  const ch = [...name].find(c => /[\p{L}\p{N}]/u.test(c)) ?? '';
  const code = ch.charCodeAt(0);
  return code >= 0xac00 && code <= 0xd7a3 ? CHO_GROUP[Math.floor((code - 0xac00) / 588)] : 4;
}
