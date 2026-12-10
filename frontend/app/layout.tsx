import type { Metadata } from 'next';
import './globals.css';
export const metadata:Metadata={title:'Dental Smile · Votre accueil, simplement',description:'Assistant de réception et rendez-vous — prototype Dental Smile Casablanca.'};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="fr"><body>{children}</body></html>;}
