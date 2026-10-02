export type Song = {
  song_id: string;
  title: string;
  artist: string;
};

export async function getSongs(): Promise<Song[]> {
  const apiUrl = process.env.SETLISTER_API_URL ?? "http://localhost:8000";
  const res = await fetch(`${apiUrl}/songs`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`failed to load songs: ${res.status}`);
  }
  return res.json();
}

const CONNECTION_ERROR_MESSAGE =
  "백엔드 API에 연결할 수 없습니다. `uv run uvicorn setlister.api.main:app --reload`로 서버를 먼저 실행하세요.";

export function SongsTable({ songs, error }: { songs: Song[]; error: string | null }) {
  return (
    <main className="mx-auto max-w-2xl p-8">
      <h1 className="mb-6 text-2xl font-semibold">Song Catalog</h1>
      {error ? (
        <p className="text-red-600">{error}</p>
      ) : (
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b">
              <th className="py-2">Title</th>
              <th className="py-2">Artist</th>
            </tr>
          </thead>
          <tbody>
            {songs.map((song) => (
              <tr key={song.song_id} className="border-b">
                <td className="py-2">{song.title}</td>
                <td className="py-2">{song.artist}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}

/* v8 ignore start -- async Server Component; Vitest/RTL don't support these
   (see Next.js docs: app/02-guides/testing/vitest.md). `getSongs` and
   `SongsTable` above carry the actual logic and are unit tested; this thin
   wrapper is verified by manual browser check instead. */
export default async function Home() {
  let songs: Song[] = [];
  let error: string | null = null;

  try {
    songs = await getSongs();
  } catch {
    error = CONNECTION_ERROR_MESSAGE;
  }

  return <SongsTable songs={songs} error={error} />;
}
/* v8 ignore stop */
