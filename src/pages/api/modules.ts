import type { APIRoute } from 'astro';
import { getAllModules } from '../../data/modules';
import { getMaterialsVersionFromFirestore } from '../../firebase/firestore';

export const GET: APIRoute = async () => {
  try {
    const version = await getMaterialsVersionFromFirestore();
    const modules = await getAllModules(version);
    return new Response(JSON.stringify(modules), {
      status: 200,
      headers: {
        'Content-Type': 'application/json',
        'X-Catalogue-Version': String(version),
        'Cache-Control': 'public, max-age=300, s-maxage=3600, stale-while-revalidate=86400',
      },
    });
  } catch (error) {
    return new Response(
      JSON.stringify({ error: error instanceof Error ? error.message : 'Failed to fetch modules catalogue' }),
      {
        status: 500,
        headers: { 'Content-Type': 'application/json' },
      }
    );
  }
};
