import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import './globals.css';

export const metadata: Metadata = {
  title: '장사친구 | 사장님 마케팅 에이전트',
  description: '공공데이터 분석 결과로 우리 가게를 진단하고 마케팅 전략을 만들어 드립니다.',
  // 브라우저 탭 아이콘: 다크 모드 탭에서는 밝은 심볼
  icons: {
    icon: [
      { url: '/logo-symbol.svg', type: 'image/svg+xml', media: '(prefers-color-scheme: light)' },
      { url: '/logo-symbol-dark.svg', type: 'image/svg+xml', media: '(prefers-color-scheme: dark)' },
    ],
  },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko">
      <head>
        {/* 디자인 시스템(doc/design 의 복사본). 고치지 말고 원본이 바뀌면 다시 복사한다 */}
        <link rel="stylesheet" href="/design/tokens.css" />
        <link rel="stylesheet" href="/design/components/bundle.css" />
      </head>
      <body>{children}</body>
    </html>
  );
}
