import i18n from 'i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
import { initReactI18next } from 'react-i18next';

import enTranslations from './locales/en.json';
import zhTranslations from './locales/zh.json';

i18n.use(LanguageDetector)
	.use(initReactI18next)
	.init({
		resources: {
			en: { translation: enTranslations },
			zh: { translation: zhTranslations },
		},
		// 平台默认中文（门户也是中文的，子应用跟着走）。
		// 只认 localStorage 里显式选过的语言（语言开关会写进去），
		// 不跟着浏览器的 Accept-Language 走，避免英文系统上变成英文界面。
		fallbackLng: 'zh',
		supportedLngs: ['zh', 'en'],
		interpolation: {
			escapeValue: false,
		},
		detection: {
			order: ['localStorage'],
			caches: ['localStorage'],
			lookupLocalStorage: 'ai_platform_lang',
		},
	});

export default i18n;
