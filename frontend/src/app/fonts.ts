import { JetBrains_Mono } from "next/font/google";
import localFont from "next/font/local";

// Pretendard Variable (SIL OFL 1.1, license next to the file) draws Korean and Latin together.
const pretendard = localFont({
  src: "./fonts/PretendardVariable.woff2",
  variable: "--font-pretendard",
  weight: "45 920",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
});

export const fontVariables = `${pretendard.variable} ${jetbrainsMono.variable}`;
