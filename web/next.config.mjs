/** @type {import('next').NextConfig} */
// 서버 없이 정적 파일만 배포 (web/out). trailingSlash: /agent/ 가 agent/index.html 로 나와 어느 정적 호스팅에서도 열린다
export default { output: 'export', trailingSlash: true };
