"""Rank RSS evidence before spending the weekly input budget."""
import re

INCIDENT = re.compile('유출|침해|해킹|랜섬웨어|탈취|피싱|불법접속|악용|서비스중단')
POLICY = re.compile('과징금|과태료|시정명령|개정|시행령|행정처분|입법예고|고시|조사결과|의무화')
AUDIT = re.compile('위탁|수탁|백업|인증심사|ISMS|개인정보|계정|접근권한|복구|파기|취약점|패치|권고')
FOLLOW_UP = re.compile('재가동|가동[을]?재개|생산[을]?재개|서비스[를]?재개|정상화|복구완료|전면복구|조사착수|수사전환|피해확대|정정|추가유출|후속조치')
PROMO = re.compile('출시|수상|협약|웨비나|세미나|참가|박람회|수주|공급계약|선정|부스|모집|개최')


def select(rows, limit=150):
    candidates = []
    for row in rows:
        if not row['body'].strip():
            continue
        title = row['title'].upper()
        key = re.sub(r'[\W_]+', '', title)
        context = re.sub(r'\s+', '', row['body'][:500].upper())
        priority = 5 * bool(INCIDENT.search(key)) + 6 * bool(POLICY.search(key))
        priority += 3 * bool(AUDIT.search(key)) + 2 * bool(POLICY.search(context))
        priority += 12 * bool(FOLLOW_UP.search(key)) + 6 * bool(FOLLOW_UP.search(context))
        priority += bool(INCIDENT.search(context)) + bool(AUDIT.search(context))
        if PROMO.search(key) and not (INCIDENT.search(key) or POLICY.search(key)):
            priority -= 7
        grams = {key[i:i+3] for i in range(len(key)-2)} or {key}
        candidates.append((priority, row, grams))
    candidates.sort(key=lambda entry: (entry[0], entry[1]['published'], len(entry[1]['body'])), reverse=True)
    groups = []
    for score, row, grams in candidates:
        for known, reports in groups:
            shorter = min(len(grams), len(known))
            if known == grams or (shorter >= 5 and len(grams & known) >= .58 * shorter):
                reports.append((score, row))
                break
        else:
            groups.append((grams, [(score, row)]))
    # Keep a second account when it adds context, behind equally important new events.
    ranked = []
    for _, reports in groups:
        score, first = reports[0]
        ranked.append((score, first))
        for other_score, other in reports[1:]:
            if other['body'] != first['body']:
                ranked.append((other_score - 3, other))
                break
    ranked.sort(key=lambda pair: (pair[0], pair[1]['published']), reverse=True)
    chosen = [row for _, row in ranked[:limit]]
    return sorted(chosen, key=lambda row: (row['published'], row['url']))
