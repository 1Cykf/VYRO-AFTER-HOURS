// Returns public Spotify OAuth Client ID if configured via SPOTIFY_CLIENT_ID env var.
export default function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "GET") {
    res.status(405).json({ error: "method" });
    return;
  }
  const clientId = String(process.env.SPOTIFY_CLIENT_ID || "").trim();
  res.status(200).json({ clientId });
}
