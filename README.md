# SKY AI Bridge

Layanan sederhana untuk alur **tugas → OpenAI membuat draf → Claude meninjau**.

## Keamanan
- Jangan commit API key atau access token ke Git.
- Isi rahasia hanya melalui Environment Variables pada penyedia hosting.
- Endpoint `POST /run` wajib memakai header `Authorization: Bearer <SKY_AI_ACCESS_TOKEN>`.
- Endpoint `GET /health` hanya untuk pemeriksaan kesehatan dan tidak mengungkap rahasia.

## Environment Variables
Wajib diatur pada hosting:
- `OPENAI_API_KEY`: API key OpenAI.
- `ANTHROPIC_API_KEY`: API key Anthropic.
- `SKY_AI_ACCESS_TOKEN`: token acak panjang untuk mengunci endpoint SKY AI.
- `OPENAI_MODEL`: ID model yang benar-benar tersedia pada akun OpenAI API.
- `CLAUDE_MODEL`: ID model yang benar-benar tersedia pada akun Anthropic API.

Opsional:
- `OPENAI_BASE_URL` (default `https://api.openai.com/v1`)
- `ANTHROPIC_BASE_URL` (default `https://api.anthropic.com`)
- `PORT` (default `10000`)

## API
`GET /health` → `{"status":"ok","service":"SKY AI"}`

`POST /run` dengan JSON:
```json
{"task":"Tulis ringkasan rencana touring Medan-Sabang"}
```

Header:
```
Authorization: Bearer <SKY_AI_ACCESS_TOKEN>
Content-Type: application/json
```

Respons memuat `draft` dari OpenAI dan `reviewed_result` dari Claude.

## Menjalankan lokal
Python 3:
```bash
python app.py
```

Blueprint `render.yaml` disiapkan untuk deployment Render. Paket hosting gratis tidak membuat penggunaan API OpenAI/Anthropic menjadi gratis; kedua penyedia dapat mengenakan biaya API sesuai akun dan pemakaian. Pilih model yang tersedia di akun masing-masing sebelum menguji.
