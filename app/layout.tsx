import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";
import QueryProvider from "@/components/QueryProvider";
import { GlobalPlayerProvider } from "@/contexts/GlobalPlayerContext";
import DeferredGlobalPlayer from "@/components/DeferredGlobalPlayer";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import SmoothScrolling from "@/components/SmoothScrolling";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "MyCíne",
  description: "Xem phim trực tuyến miễn phí",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="vi"
      className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      suppressHydrationWarning
    >
      <head>
        <link rel="preconnect" href="https://phimapi.com" crossOrigin="anonymous" />
        <link rel="dns-prefetch" href="https://phimimg.com" />
        <link rel="dns-prefetch" href="https://vsmov.com" />
        <link rel="dns-prefetch" href="https://p16-oec-sg.ibyteimg.com" />
      </head>
      <body className="min-h-screen flex flex-col bg-white text-zinc-900 dark:bg-zinc-950 dark:text-zinc-50 transition-colors duration-300">
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
          <QueryProvider>
            <GlobalPlayerProvider>
              <Navbar />
              <SmoothScrolling>
                <div className="flex-1 flex flex-col">
                  {children}
                </div>
              </SmoothScrolling>
              <Footer />
              <DeferredGlobalPlayer />
            </GlobalPlayerProvider>
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
