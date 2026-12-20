import {defineConfig} from 'vite'
export default defineConfig({
 esbuild:{jsx:'automatic'},
 server:{host:'127.0.0.1',port:5174,strictPort:true,proxy:{
 '/api':{target:'https://opspilot-api-prathampvv.onrender.com',changeOrigin:true}
 }}
})
