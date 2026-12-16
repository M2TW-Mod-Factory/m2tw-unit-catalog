// @ts-check
/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'M2TW Unit & Mount Visual Codex',
  tagline: '30 Mods · Unarmed T-pose Front & Back · Skeletons, Animations, Equipment & SHA-256 Index',
  url: 'https://codex.kiwireich.com',
  baseUrl: '/',
  organizationName: 'M2TW-Mod-Factory',
  projectName: 'm2tw-unit-catalog',
  onBrokenLinks: 'warn',
  future: {
    v4: true,
    faster: true,
  },
  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },
  markdown: {
    format: 'md',
    hooks: {
      onBrokenMarkdownLinks: 'warn',
    },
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
        title: 'M2TW Visual Codex',
        items: [
          {
            to: '/codex',
            label: 'Codex / 圖鑑瀏覽',
            position: 'left',
          },
          {
            type: 'docSidebar',
            sidebarId: 'catalogSidebar',
            position: 'left',
            label: 'Guide / 說明',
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
        copyright: 'M2TW-Mod-Factory · M2EX Unit & Mount Visual Codex',
      },
    }),
};

export default config;
