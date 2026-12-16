// @ts-check
/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'M2TW 全模組兵模與戰馬圖鑑',
  tagline: '30 個模組 · 無武裝 T-pose 正背面雙視角 · 骨架／動作／武裝／SHA256 索引',
  url: 'https://codex.kiwireich.com',
  baseUrl: '/',
  organizationName: 'M2TW-Mod-Factory',
  projectName: 'm2tw-unit-catalog',
  onBrokenLinks: 'warn',
  onBrokenMarkdownLinks: 'warn',
  i18n: {
    defaultLocale: 'zh-Hant',
    locales: ['zh-Hant'],
  },
  markdown: {
    format: 'md',
  },
  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          routeBasePath: '/',
          sidebarPath: './sidebars.js',
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],
  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      colorMode: {
        defaultMode: 'dark',
        disableSwitch: false,
        respectPrefersColorScheme: false,
      },
      navbar: {
        title: 'M2TW 兵模與戰馬圖鑑',
        items: [
          {
            type: 'docSidebar',
            sidebarId: 'catalogSidebar',
            position: 'left',
            label: '文化圈分類',
          },
          {
            href: 'https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog',
            label: 'GitHub',
            position: 'right',
          },
        ],
      },
      footer: {
        style: 'dark',
        copyright: 'M2TW-Mod-Factory · M2EX Unit & Mount Visual Catalog',
      },
    }),
};

export default config;
