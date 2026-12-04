import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import './globals.css';

export const metadata: Metadata = {
  title: '장사친구 | 가게 성적표',
  description: '우리 가게의 경쟁력, 손님 구성, 동네 유동인구를 한 화면에서 봅니다.',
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
