# Clip Vote Audit

Audit blind video comparisons from an offline CSV. The same candidate can appear on the left or right. Normalize votes before comparing model versions and find clips that need another look.

```sh
python audit.py reviews.csv --candidate v2
python -m unittest -v
```

The synthetic example contains seven reviews. Two clips qualify at the default minimum of three reviewers. The overall MOS change is zero. One clip improves by a point and another drops by a point with split preferences. A third needs more votes.

| Column | Contract |
|---|---|
| clip, rater | Use pseudonyms. Each pair must be unique |
| left, right | Same two version IDs throughout, presentation order may vary |
| mos_left, mos_right | Individual scores from 1 to 5. Higher is better |
| pick | L or R for a preferred side, = for a tie |

The tool computes each clip's mean opinion scores and paired change. G/S/B denotes candidate preferred, tied and baseline preferred. A pair of distinct reviewers agrees when their normalized decisions match. Preference fractions and score deltas weight each qualifying clip equally. Rater IDs stay out of reports.

The optional `--strict` flag returns exit 1 for disagreement between G and B, negative MOS change, or fewer than `--minimum` raters. Invalid data exits 2. The 95% percentile interval uses 2,000 deterministic whole-clip bootstrap draws. It assumes independent clips and does not account for shared raters or related scenes. It is unavailable for one clip. A small demo cannot establish model superiority.

## Did reviewers see both presentation orders?

A candidate winning four times on the left can have the same score as one winning twice on each side. Before interpreting that result, inspect where the candidate appeared.

```sh
python audit.py reviews.csv --candidate v2 --check-order
```

For each clip, `candidate_side.L` and `candidate_side.R` count G/S/B votes when the candidate was shown on that side. For example, on `platform` the two right-side appearances give one candidate win and one tie. A tie counts as an appearance.

`one_sided_clips` lists clips meeting the rater minimum where the candidate always appeared on the same side. In the sample, lowering `--minimum` to 1 adds `station` to this list. Use it to plan another review with the sides swapped. Seeing both orders does not establish randomization or rule out position effects. This check leaves the scores and strict exit status unchanged.

中文说明：校正盲测视频的左右顺序，按片段等权汇总评分、偏好和评审一致率。默认少于三位评审的片段单独列出，不参与整体统计。用 `--check-order` 找出候选版本始终出现在同一侧的达标片段。只读标注 CSV，无需上传视频。
