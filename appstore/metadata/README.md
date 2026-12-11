# App Store texts / دەقەکانی App Store

هەر فۆڵدەرێک زمانێکی پەڕەی ئەپەکەیە لە App Store. تەنها ئەو فایلانەی لێرەن دەنووسرێن؛
زمانێکی نوێ ئەوەی کەمیەتی (ناو، subtitle، وەسف، لینکەکان) لە پەڕەی en-US کۆپی دەکات.

| folder | why |
|---|---|
| `en-US` | primary page (US and fallback) |
| `en-GB` | English page that Iraq and most countries search |
| `ar-SA` | Arabic page — Iraq's second searched language |

Files: `keywords.txt` (max 100), `name.txt` / `subtitle.txt` (max 30), `promotional_text.txt` (max 170),
`description.txt`, `release_notes.txt` (What's New), `support_url.txt`, `marketing_url.txt`, `privacy_url.txt`.
Words in the name and subtitle are already searchable, so keywords don't repeat them (no spaces after commas).

Run: GitHub → Actions → "Upload Menare to App Store Connect" → version, `listing` = plan (only show) or apply.
`submit` attaches the newest processed build of that version and sends it to App Review.
Script: `appstore/listing.py`.

Design & Development Hemn A.Muhammad
