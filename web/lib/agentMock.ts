// 목업 버전에 보여 줄 결과: 체험용 가게로 에이전트를 실제로 한 번씩 돌려 받은 결과(lib/agentMock/*.json).
// 다시 만들려면 api 서버에 같은 요청을 보내 /marketing/jobs/<id> 의 result 를 이 모양으로 저장한다.
import type { Result, TaskKey } from './agent';
import content from './agentMock/content.json';
import strategy from './agentMock/strategy.json';
import tactic from './agentMock/tactic.json';

export type Saved = { store: { id: string; name: string; industry: string; area: string | null }; query: string; ran: string; model: string; elapsed: number; result: Result };
export const MOCKS = { strategy, tactic, content } as unknown as Record<TaskKey, Saved>;
