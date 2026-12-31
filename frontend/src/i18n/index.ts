import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import enAuth from "@/locales/en/auth.json";
import enExternal from "@/locales/en/external.json";
import enGenerate from "@/locales/en/generate.json";
import enGame from "@/locales/en/game.json";
import enJeopardy from "@/locales/en/jeopardy.json";
import enLearn from "@/locales/en/learn.json";
import enLinktest from "@/locales/en/linktest.json";
import enPlay from "@/locales/en/play.json";
import enResearch from "@/locales/en/research.json";
import enCommon from "@/locales/en/common.json";
import enProfile from "@/locales/en/profile.json";
import enQuiz from "@/locales/en/quiz.json";
import enSecurity from "@/locales/en/security.json";
import plAuth from "@/locales/pl/auth.json";
import plExternal from "@/locales/pl/external.json";
import plGenerate from "@/locales/pl/generate.json";
import plGame from "@/locales/pl/game.json";
import plJeopardy from "@/locales/pl/jeopardy.json";
import plLearn from "@/locales/pl/learn.json";
import plLinktest from "@/locales/pl/linktest.json";
import plPlay from "@/locales/pl/play.json";
import plResearch from "@/locales/pl/research.json";
import plCommon from "@/locales/pl/common.json";
import plProfile from "@/locales/pl/profile.json";
import plQuiz from "@/locales/pl/quiz.json";
import plSecurity from "@/locales/pl/security.json";
import { getSavedLocale } from "@/lib/locale";

// teksty interfejsu: nowy jezyk = nowy folder w locales/
export const resources = {
  pl: {
    common: plCommon,
    auth: plAuth,
    profile: plProfile,
    quiz: plQuiz,
    security: plSecurity,
    generate: plGenerate,
    external: plExternal,
    learn: plLearn,
    game: plGame,
    jeopardy: plJeopardy,
    linktest: plLinktest,
    play: plPlay,
    research: plResearch,
  },
  en: {
    common: enCommon,
    auth: enAuth,
    profile: enProfile,
    quiz: enQuiz,
    security: enSecurity,
    generate: enGenerate,
    external: enExternal,
    learn: enLearn,
    game: enGame,
    jeopardy: enJeopardy,
    linktest: enLinktest,
    play: enPlay,
    research: enResearch,
  },
};

i18n.use(initReactI18next).init({
  resources,
  lng: getSavedLocale(),
  fallbackLng: "pl",
  ns: [
    "common",
    "auth",
    "profile",
    "quiz",
    "security",
    "generate",
    "external",
    "learn",
    "play",
    "linktest",
    "game",
    "jeopardy",
    "research",
  ],
  defaultNS: "common",
  interpolation: { escapeValue: false },
});

export default i18n;
