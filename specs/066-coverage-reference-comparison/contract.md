# 066 계약

root E:/TrackSync/experiments/review-066,plan source065-bilingual,query/gold source064.
prepare_066.py: prepare(root),verify(root),bind_execution(root).
공식Music3ID/새Apple3ID·고정20초2창/모델/old810/θ0.5815728306770325·8query/원문봉인을복사·SHA잠금한다.
GPU전code/환경/checkpoint/config/official code/hash를검증한다. 새모델weight학습/query추론0이다.

embed_066.py는기존embed056의버전분리된공식raw extractor이며source당1개/명령480초이하다.
music_url만사용한다. 다른URL/가수/영상대체·인증우회는없다.
성공은(2,1024)float32/norm/2창duration19.5..20.05·원본/decoded SHA·각시간/환경을기록한다.
실패를errors에남기고terminal로분류하여같은source를묵시재시도하지않는다. 성공/실패후임시audio는삭제한다.

compare_066.py: compare(root).
3source모두성공해야base810행의raw/ids/norm을바꾸지않고새6행을붙인408/816 references를만든다.
일부실패시status=source_access_incomplete,baseline/expanded검색비교를실행하지않는다. 실패도실험artifact/Trace로남긴다.
전체성공시source064의8query를재사용해per-song최대cosine전체순위와고정θ를대조한다.
원래405 baseline score/rank/top1/수락은float32허용치·정확순서/판정동일을검증한다.
원문span과원래strict outside3/비가창5는불변이다. 새catalog에서065 source_human_candidate와검증providerID를연결한파생membership을별도기록한다.
원래405에는대상ID0/3,확장408에는3/3이라는catalog coverage변화를모델학습향상으로표시하지않는다.
known0/수락0의정밀도는null이며새조건의fixedacceptance도관측분모와함께보고한다.
같은8개는목적성개발자료이며독립95%평가가아니다.theta/ref source를새점수로재선택하지않는다.

log_066.py는참조추론/접근실패·기록query비교/요약Trace·Issue를만들고source064 goldDataset을참조한다.
새Dataset/원문수정0·부모17run9Dataset13Issue/기존Dataset행·원본/보호199SHA를보존한다.
추론시간과Trace기록시간을구분하고E/F onlineSQLite/artifactSHA·065/모델계보/최종bundle·재게시추가0을검증한다.
