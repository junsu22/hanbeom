import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "WithBuddy 2.0 — AI 지식 어시스턴트",
  description: "문서, 노션, 이미지를 지식으로 — WithBuddy 2.0과 함께",
  icons: { icon: "/buddy2.png" },
};

// Injected before React hydrates to prevent theme flash
const themeScript = `
(function() {
  try {
    var t = sessionStorage.getItem('wb_theme');
    if (!t) t = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', t);
  } catch(e) {}
})();
`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ko" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="h-full antialiased">{children}</body>
    </html>
  );
}
