import type { APIRoute } from 'astro';
import { getAllMaterials } from '../../data/materials';
import { getMaterialsVersionFromFirestore } from '../../firebase/firestore';

export const GET: APIRoute = async () => {
  try {
    const version = await getMaterialsVersionFromFirestore();
    const materials = await getAllMaterials(version);
    return new Response(JSON.stringify(materials), {
      status: 200,
      headers: {
        'Content-Type': 'application/json',
        'X-Catalogue-Version': String(version),
        'Cache-Control': 'public, max-age=300, s-maxage=3600, stale-while-revalidate=86400',
      },
    });
  } catch (error) {
    return new Response(
      JSON.stringify({ error: error instanceof Error ? error.message : 'Failed to fetch materials catalogue' }),
      {
        status: 500,
        headers: { 'Content-Type': 'application/json' },
      }
    );
  }
};
