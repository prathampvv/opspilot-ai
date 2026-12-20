export default {
  build:{rollupOptions:{output:{manualChunks:{react:["react","react-dom"],charts:["recharts"]}}}},
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api/": {
        target: "http://127.0.0.1:8000",
        rewrite: (path) => path.slice(4),
      },
    },
  },
};
