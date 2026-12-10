import type { NextConfig } from 'next';
const config: NextConfig = {
  async rewrites() {
    return [{source:'/api/:path*',destination:`${process.env.BACKEND_URL || 'http://127.0.0.1:8000'}/api/:path*`}];
  },
  poweredByHeader: false,
  async headers() { return [{source:'/:path*', headers:[
    {key:'X-Content-Type-Options',value:'nosniff'},
    {key:'X-Frame-Options',value:'DENY'},
    {key:'Referrer-Policy',value:'same-origin'},
    {key:'Content-Security-Policy',value:"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"}
  ]}]; }
};
export default config;
