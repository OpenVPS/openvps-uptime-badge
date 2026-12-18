# openvps-uptime-badge

أداة بتاخد سجل فحوصات (up/down) وتطلع منه بادج SVG صغير بنسبة التشغيل، مع ملخص JSON فيه عدد الانقطاعات وأطولها. بتحسب الوقت مش عدد الفحوصات، يعني الانقطاع اللي دام ساعة بيأثر أكتر من فحص واحد واقع. بايثون 3 بدون مكتبات.

Turns a history of up/down checks into a small SVG uptime badge, plus a JSON summary with the incident count and the longest outage. It measures time, not the number of checks, so a one-hour outage weighs more than a single failed check. Pure Python 3, no dependencies.

## التثبيت / Install

```bash
git clone https://github.com/OpenVPS/openvps-uptime-badge.git
cd openvps-uptime-badge
```

## الاستخدام / Usage

```bash
# بادج لآخر 30 يوم
python3 uptime_badge.py --history checks.jsonl --output badge.svg

# لابل مخصص ونافذة أسبوع
python3 uptime_badge.py --history checks.jsonl --label "api uptime" --window-days 7 --output api.svg

# الملخص كـ JSON من غير ما تكتب بادج؟ اكتبه واطلع الملخص
python3 uptime_badge.py --history checks.jsonl --output badge.svg --json
```

## سجل الفحوصات / The history file

كل سطر فحص واحد، و`ts` وقت الفحص و`ok` حالته:

```json
{"ts": "2026-12-18T09:00:00Z", "ok": true}
{"ts": "2026-12-18T09:05:00Z", "ok": false}
{"ts": "2026-12-18T09:10:00Z", "ok": true}
```

بيقرا كمان ملف JSON واحد فيه `samples`، أو `status` بدل `ok` بقيم `up` و`down`. السطور البايظة بتتخطى بتنبيه.

It also reads a single JSON file with a `samples` list, and accepts `status` with `up` or `down` instead of `ok`. Bad lines are skipped with a warning.

## الخيارات / Options

- `--history PATH`: ملف السجل (الافتراضي `checks.jsonl`) / history file.
- `--window-days N`: النافذة بالأيام (الافتراضي 30) / how far back to measure.
- `--label TEXT`: نص الجزء الشمال من البادج (الافتراضي `uptime`).
- `--output PATH`: ملف الـ SVG (الافتراضي `badge.svg`) / where to write the badge.
- `--decimals N`: عدد الأرقام بعد العلامة (الافتراضي 2) / digits after the point.
- `--green N`: النسبة اللي فوقها أخضر (الافتراضي 99.5) / green threshold.
- `--yellow N`: النسبة اللي فوقها أصفر (الافتراضي 98) / yellow threshold.
- `--json`: يطبع الملخص / print the summary as JSON.

## إزاي بيحسب / How the uptime is computed

كل فحص بيمثل المدة لحد الفحص اللي بعده. الأداة بتجمع مدد الحالة الشغالة ومدد الوقوف جوه النافذة، والنسبة = وقت التشغيل ÷ الوقت الكلي. الانقطاع بيتحسب لما الحالة تتغير من شغال لوقف، وأطول انقطاع هو أطول مدة متصلة. الفحص الأخير مالوش مدة، فبيستخدم للحالة الحالية بس.

Each check covers the time until the next one. The tool adds up the up intervals and the down intervals inside the window; the percentage is up time divided by total time. An incident is a change from up to down, and the longest outage is the longest unbroken down run. The last check has no duration yet, so it only sets the current state.

الألوان: أخضر فوق حد `--green`، أصفر فوق `--yellow`، أحمر تحت كده، وأحمر برضه لو الخدمة واقعة دلوقتي حتى لو النسبة عالية.

Colors: green at or above `--green`, yellow at or above `--yellow`, red below that, and red whenever the service is down right now even if the percentage is high.

## أكواد الخروج / Exit codes

- `0`: النسبة فوق الحد الأحمر والخدمة شغالة / fine.
- `1`: النسبة تحت `--yellow` أو الخدمة واقعة دلوقتي / below the yellow threshold or down now.
- `2`: ملف السجل مش مقروء / the history file cannot be read.

## كل 5 دقايق / Every five minutes

```bash
# سجّل الفحص
curl -fsS --max-time 5 https://example.com/health >/dev/null \
  && echo "{\"ts\":\"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",\"ok\":true}" >> checks.jsonl \
  || echo "{\"ts\":\"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",\"ok\":false}" >> checks.jsonl

# حدّث البادج
python3 uptime_badge.py --history checks.jsonl --output /var/www/status/badge.svg
```

## في README / In your README

```markdown
![uptime](https://example.com/status/badge.svg)
```

## الترخيص / License

MIT
