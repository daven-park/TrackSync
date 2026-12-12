# 042 계약

순수 pipeline/review_diagnostics.py:
- ReviewedIdentity(song_id,title,artist,itunes_track_id optional), CatalogFinding(enum exact_reference/possible_same_song/title_only/artist_only/metadata_not_found), CatalogAudit(identity,kind,matching_ids).
- audit_catalog(identity,base:Sequence[CatalogEntry])->CatalogAudit: NFKC/casefold/공백·구두점정규형.
  동일song/providerID가우선,제목+가수동일은같은곡가능성(발매본자동병합금지),제목만/가수만은후보단서,없음은metadata_not_found.
  alias/정답역추론을자동생성하지않는다. Music의혼합크레딧은provider의단일author를별도증거로사용한다.
- reviewed_summary(candidates:Sequence[DraftCandidate],actions:Sequence[ReviewAction])->ReviewDiagnosticSummary.
  item별latest recorded_at,알수없는item거절,confirm/correct만song확정분모. unsure/not_singing은곡정확도분모제외.
  threshold_only accepted/correct/wrong/unknown,기존triage autoaccepted reviewed확정/미검수/미확정분모를별도반환.
  분모0은precision=None,전체서비스accuracy필드는없다. audit표본은이집계와섞지않고별도목록으로남긴다.

scripts/diagnose_042.py:
- --stage prepare: /api/export를동결하고8판정/405metadata/400catalog/83candidate/vector·원래reference SHA를manifest로보존한다.
  실제data/기존action수정없음. publicprovider응답bytes/URL/시각/hash·음원후보선정근거를보존한다.
  selectediTunesID4개는동일IDlookup,MusicID는Music metadata의title/author로iTunes검색해정규형제목+가수가유일일치한경우만제안한다.
  lookup/preview오류는다른후보로대체하지않고막힘을기록한다.
- --stage compare: 새query/model학습없음. 033 sony_adapter CLEWS/CQTNet checkpoint/device/seed/float32/20초10초와기존cosine을동일하게사용한다.
  새preview는E별도temporary에서download→decode→SHA→각모델임베딩→삭제. 곡/모델별재개가능,각명령10분미만.
  base refs.npz앞부분/IDs를복사해400곡prefix유지,추가vector와provider/reference/songid연결·실패기록을별도파일로저장한다.
  원래query와base refs로83개top5를두모델모두재현한후확장refs로재계산한다.
  primary는사용자가본원래preview와시작이일치하는querywindow. secondary는원래전체후보max集計.
  두조건모두전83개결과를저장한다. 6확정/2미확정/나머지미검수를분리하며낙관조건만고르지않는다.
  threshold/margin/windowagreement를바꾸지않는다. 공식raw거리비교/새독립평가가아니다.
- E:/TrackSync/experiments/review-042에inputs/provenance/results/references/report를저장한다. 임계값/실험조건은prepare시고정한다.
- MLflow新run: dataset_role=assisted_development_diagnostic,eligible_for_independent_test=false,parent_run=037실제run.
  기존run/action/expectations덮기없음. 입력hash/provider·결과/실패/시간/코드·preview와전체수치를artifact로보존한다.
- specs/042.../REPORT.md와USER_ACTIONS.md에실측표·다음단계·사용자필수/선택을쓴다.
  기존8개·73보류전수검수강제없음. 独立평가에는새점수미노출자료/사전protocol/사람정답이필요함을명시한다.
