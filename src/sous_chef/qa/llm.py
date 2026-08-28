"""要約層（仕様書 4.4）。Claude API を用いて、検索された活動ログから

事実ベースの要約回答を生成する。ガードレール：
  - 推測・評価を含めず、事実ベースの要約のみ
  - 回答には必ず一次ソースへのリンクを付与
  - 自己申告と検証済み実態が食い違う場合は「⚠️未検証」フラグを含める
"""
from __future__ import annotations

from dataclasses import dataclass

from anthropic import Anthropic

from sous_chef.config import settings
from sous_chef.qa.activity_source import ActivityEntry

_SYSTEM_PROMPT = """\
あなたは部長向けに現場の状況を要約して報告するアシスタントです。以下のルールを厳守してください。

1. 与えられた「活動ログ」に書かれている事実のみに基づいて回答すること。推測・評価・憶測（「頑張っている」「遅れがちだ」等の主観的評価）は一切含めないこと。
2. ログに書かれていないことは「ログからは確認できません」と明記すること。
3. 回答で言及した事実には、対応する一次ソースリンクを必ず付記すること（例: (出典: <link>)）。
4. 各活動ログには self_reported_status（自己申告）と verified_status（検証済み実態）が付与されている。
   両者が異なり、かつ verified_status が設定されている場合は、その事実の記述に必ず「⚠️未検証」フラグを付けること。
5. 優先順位づけ・人事評価につながるような判断・格付けは行わないこと。それらは人間（部長）の役割である。
6. 日本語で、簡潔な箇条書き中心に回答すること。
"""


@dataclass
class QAResult:
    answer: str
    had_unverified_flag: bool
    targets: list[str]


def _format_entry(entry: ActivityEntry) -> str:
    verified_note = ""
    if entry.verified_status is not None and entry.verified_status != entry.self_reported_status:
        verified_note = f" [⚠️自己申告={entry.self_reported_status} / 検証済み={entry.verified_status}]"
    return (
        f"- who={entry.who} when={entry.when.isoformat()} source={entry.source}\n"
        f"  what={entry.what}{verified_note}\n"
        f"  link={entry.link}"
    )


def answer_question(question: str, entries: list[ActivityEntry]) -> QAResult:
    if not entries:
        return QAResult(
            answer="関連する活動ログが見つかりませんでした。対象期間やキーワードを変えて再度お試しください。",
            had_unverified_flag=False,
            targets=[],
        )

    context = "\n".join(_format_entry(e) for e in entries)
    client = Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model=settings.claude_model,
        max_tokens=1024,
        system=_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"# 活動ログ\n{context}\n\n# 質問\n{question}",
            }
        ],
    )
    answer_text = "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    )
    had_unverified_flag = "⚠️" in answer_text or any(
        e.verified_status is not None and e.verified_status != e.self_reported_status for e in entries
    )
    targets = sorted({e.who for e in entries})
    return QAResult(answer=answer_text, had_unverified_flag=had_unverified_flag, targets=targets)
