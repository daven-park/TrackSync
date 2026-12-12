# 070 로컬 실험 입력 계약

`scripts/recognition_bundle.py --evaluation <069 경로> --model-dir <DVI 경로> --code-dir <Sony 경로> --output <번들 경로>`는 069의 `references.npz`, 동결 `catalog.json`, `catalog-search-aliases.json`과 모델 체크포인트·설정·공식 코드 3개를 검증한다. 각 파일의 SHA-256은 069에 기록된 값과 일치해야 한다. 새 번들은 임시 형제 디렉터리에서 완성 후 게시한다. 이미 있는 번들은 SHA를 다시 확인해서 재사용한다. 파일이 누락됐거나 SHA가 다르면 오류로 끝난다.

`verify_bundle(root: Path) -> None`은 같은 고정 SHA로 번들의 실행 파일을 확인한다. 020은 GPU 어댑터를 불러오기 전에 이 함수를 호출한다. 모델 버전은 `clews_dvi_best`, 408곡·816개 레퍼런스, 판단 기준은 20초·cosine ≥ `0.5815728306770325`다.
