# -*- coding: utf-8 -*-
# fix_hotban.py - 热榜二创升级(两件事一起做):
#   一 安全过滤: 军事/时政类话题自动跳过(个人号发这类内容极易限流扣分)
#     1 热榜解析升级: 识别每个话题的分类标签(军事/社会/财经...)
#     2 敏感跳过: 分类是军事/时政的, 或标题带敏感词的, 自动不写
#     黑名单可在 news_config.json 里覆盖:
#       "hot_ban_words": ["歼", "导弹", ...]   (空列表 [] = 不按词跳)
#       "hot_ban_labels": ["军事", "时政"]     (空列表 [] = 不按分类跳)
#   二 文风升级(按你反馈改):
#     1 标题: 严禁'专家称/业内人士/这到底意味着什么'这类套话腔, 改成大白话悬念/反差/反问钩子
#     2 正文: 700-900字 -> 1000-1200字, 至少7个自然段(观点拆两段+新增'落到普通人'一段)
#     3 配图: 每篇固定生成3张AI仿真配图
# 用法: python fix_hotban.py   (可重复运行, 打过的自动跳过; 需先打过 fix_hotloop 和 fix_newshot)
import base64
import time
from pathlib import Path

PAYLOADS = [
    ('# hotban1', '# hotloop1', 'class SkipReason(Exception):', 'IyBob3Rsb29wMQojIGhvdGJhbjEKSE9UX1NUQVRFX1BBVEggPSBCQVNFX0RJUiAvICJob3Rfd3JpdHRlbi5qc29uIgoKCmRlZiBob3RfbG9hZF9zdGF0ZSgpOgogICAgaWYgSE9UX1NUQVRFX1BBVEguZXhpc3RzKCk6CiAgICAgICAgdHJ5OgogICAgICAgICAgICBkID0ganNvbi5sb2FkcyhIT1RfU1RBVEVfUEFUSC5yZWFkX3RleHQoZW5jb2Rpbmc9InV0Zi04IikpCiAgICAgICAgICAgIGlmIGlzaW5zdGFuY2UoZCwgZGljdCk6CiAgICAgICAgICAgICAgICByZXR1cm4gZAogICAgICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgICAgIHBhc3MKICAgIHJldHVybiB7fQoKCmRlZiBob3Rfc2F2ZV9zdGF0ZShzdCk6CiAgICB0cnk6CiAgICAgICAgSE9UX1NUQVRFX1BBVEgud3JpdGVfdGV4dChqc29uLmR1bXBzKHN0LCBlbnN1cmVfYXNjaWk9RmFsc2UpLCBlbmNvZGluZz0idXRmLTgiKQogICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICBwYXNzCgoKZGVmIGhvdF9yZWFkX2JvYXJkKGNmZyk6CiAgICAiIiLor7vng63mppzmnIDmlrAudHh0IC0+IFso6L+e54Gr6L2u5pWwLCDlkI3mrKEsIOivnemimOagh+mimCwg5YiG57G7KSwgLi4uXTsg5paH5Lu25LiN5a2Y5ZyoL+ino+aekOS4jeWHuui/lOWbnltdIiIiCiAgICBwID0gUGF0aChjZmcuZ2V0KCJvdXRfZGlyIikgb3IgIi4iKSAvICLng63mppwiIC8gIueDreamnOacgOaWsC50eHQiCiAgICB0cnk6CiAgICAgICAgdHh0ID0gcC5yZWFkX3RleHQoZW5jb2Rpbmc9InV0Zi04IikKICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgcHJpbnQoIiAgW+eDreamnF0g5rKh5om+5YiwIiwgc3RyKHApLCAiIChob3RfZ3JhYi5weei/mOayoei3kei/h+aIluayoeW8gGxvb3A/KSIpCiAgICAgICAgcmV0dXJuIFtdCiAgICBvdXQgPSBbXQogICAgbGluZXMgPSB0eHQuc3BsaXRsaW5lcygpCiAgICBmb3IgaWR4LCBsbiBpbiBlbnVtZXJhdGUobGluZXMpOgogICAgICAgIHMgPSBsbi5zdHJpcCgpCiAgICAgICAgaWYgbGVuKHMpIDwgMyBvciBub3Qgc1swXS5pc2RpZ2l0KCk6CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgaSA9IDAKICAgICAgICB3aGlsZSBpIDwgbGVuKHMpIGFuZCBzW2ldLmlzZGlnaXQoKToKICAgICAgICAgICAgaSArPSAxCiAgICAgICAgaWYgaSA+PSBsZW4ocykgb3Igc1tpXSAhPSAiICI6CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgcmFuayA9IGludChzWzppXSkKICAgICAgICByZXN0ID0gc1tpOl0uc3RyaXAoKQogICAgICAgIGZpcmUgPSAwCiAgICAgICAgaWYgcmVzdC5zdGFydHN3aXRoKCJb54GrIikgYW5kICLova5dIiBpbiByZXN0OgogICAgICAgICAgICBqID0gcmVzdC5maW5kKCLova5dIikKICAgICAgICAgICAgbWlkID0gcmVzdFsyOmpdCiAgICAgICAgICAgIGlmIG1pZC5pc2RpZ2l0KCk6CiAgICAgICAgICAgICAgICBmaXJlID0gaW50KG1pZCkKICAgICAgICAgICAgcmVzdCA9IHJlc3RbaiArIDI6XS5zdHJpcCgpCiAgICAgICAgaWYgbm90IHJlc3Q6CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgbGFiZWwgPSAiIgogICAgICAgIGlmIGlkeCArIDEgPCBsZW4obGluZXMpOgogICAgICAgICAgICBueCA9IGxpbmVzW2lkeCArIDFdLnN0cmlwKCkKICAgICAgICAgICAgaWYgbnguc3RhcnRzd2l0aCgi54Ot5bqmIikgYW5kICLliIbnsbs6IiBpbiBueDoKICAgICAgICAgICAgICAgIGsgPSBueC5maW5kKCLliIbnsbs6IikgKyAzCiAgICAgICAgICAgICAgICBsYWIgPSBueFtrOl0uc3BsaXQoIiAiKVswXS5zdHJpcCgpCiAgICAgICAgICAgICAgICBpZiBsYWIgYW5kICJodHRwIiBub3QgaW4gbGFiOgogICAgICAgICAgICAgICAgICAgIGxhYmVsID0gbGFiCiAgICAgICAgb3V0LmFwcGVuZCgoZmlyZSwgcmFuaywgcmVzdCwgbGFiZWwpKQogICAgcmV0dXJuIG91dAoKCiMg5pWP5oSf6K+d6aKY6buR5ZCN5Y2VKOm7mOiupCk6IOWGm+S6iy/ml7bmlL/nsbvkuKrkurrlj7flj5HluIPpq5jpo47pmaksIOWuueaYk+mZkOa1geaJo+WIhiwg6Ieq5Yqo6Lez6L+HCkhPVF9CQU5fV09SRFMgPSBbCiAgICAi5q28IiwgIuaImOacuiIsICLlr7zlvLkiLCAi6Iiq5q+NIiwgIuWGm+iIsCIsICLmvZzoiYciLCAi6L2w54K45py6IiwgIueBq+eureWGmyIsICLop6PmlL7lhpsiLAogICAgIuatpuitpiIsICLlhpvpmJ8iLCAi6YOo6ZifIiwgIuWPsOa1tyIsICLmrabnu58iLCAi5Yab5ryUIiwgIua8lOS5oCIsICLnvo7lhpsiLCAi5LqU6KeS5aSn5qW8IiwKICAgICLlm73pmLLpg6giLCAi5aSW5Lqk6YOoIiwgIuWbveWPsOWKniIsICLmma7kuqwiLCAi54m55pyX5pmuIiwgIuaLnOeZuyIsICLnmb3lrqsiLCAi5qC45q2mIiwKICAgICLmoLjlvLkiLCAi5byA5oiYIiwgIuWuo+aImCIsICLmiJjkuokiLCAi5q2m5ZmoIiwgIuW8ueiNryIsICLlvoHlhbUiLApdCkhPVF9CQU5fTEFCRUxTID0gWyLlhpvkuosiLCAi5pe25pS/Il0KCgpkZWYgcnVuX2hvdF9yb3VuZChjZmcpOgogICAgIiIi5q+P6L2u6Ieq5Yqo5LuO54Ot5qac5oyR6K+d6aKY5YaZ54Ot5qac5LqM5Yib44CCCiAgICDkvJjlhYjlhpnov57ngavova7mlbDlpJrnmoQo5oyB57ut5LiK5qacPeecn+a1gemHjyk7IOWGmei/h+eahOivnemimOiusOi/m2hvdF93cml0dGVuLmpzb27msLjkuI3ph43lhpnjgIIKICAgIOWGm+S6iy/ml7bmlL/nsbvmlY/mhJ/or53popjoh6rliqjot7Pov4co6buR5ZCN5Y2V5Y+v5ZyobmV3c19jb25maWcuanNvbumHjOeUqCBob3RfYmFuX3dvcmRzIC8gaG90X2Jhbl9sYWJlbHMg6KaG55uWKeOAggogICAgbmV3c19jb25maWcuanNvbumHjOWKoCAiaG90X2VuYWJsZWQiOiBmYWxzZSDlj6/lhbPmjok7IGhvdF9wZXJfcm91bmQ95q+P6L2u5YaZ5Yeg56+HOyBob3RfbWluX2ZpcmU95pyA5bCR6L+e54Gr5Yeg6L2u5omN5YaZIiIiCiAgICBpZiBjZmcuZ2V0KCJob3RfZW5hYmxlZCIpIGlzIEZhbHNlOgogICAgICAgIHJldHVybiAwCiAgICBwZXIgPSBpbnQoY2ZnLmdldCgiaG90X3Blcl9yb3VuZCIpIG9yIDEpCiAgICBtaW5fZmlyZSA9IGludChjZmcuZ2V0KCJob3RfbWluX2ZpcmUiKSBvciAyKQogICAgYmFuX3dvcmRzID0gbGlzdChjZmcuZ2V0KCJob3RfYmFuX3dvcmRzIikgaWYgY2ZnLmdldCgiaG90X2Jhbl93b3JkcyIpIGlzIG5vdCBOb25lIGVsc2UgSE9UX0JBTl9XT1JEUykKICAgIGJhbl9sYWJlbHMgPSBzZXQoY2ZnLmdldCgiaG90X2Jhbl9sYWJlbHMiKSBpZiBjZmcuZ2V0KCJob3RfYmFuX2xhYmVscyIpIGlzIG5vdCBOb25lIGVsc2UgSE9UX0JBTl9MQUJFTFMpCiAgICBib2FyZCA9IGhvdF9yZWFkX2JvYXJkKGNmZykKICAgIGlmIG5vdCBib2FyZDoKICAgICAgICByZXR1cm4gMAogICAgc3QgPSBob3RfbG9hZF9zdGF0ZSgpCiAgICBwb29sID0gW10KICAgIGZvciB0IGluIGJvYXJkOgogICAgICAgIGlmIHRbMl0gaW4gc3Q6CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgaWYgdFszXSBhbmQgdFszXSBpbiBiYW5fbGFiZWxzOgogICAgICAgICAgICBwcmludCgiICBb54Ot5qacXSDot7Pov4fmlY/mhJ/liIbnsbsoIiArIHRbM10gKyAiKToiLCB0WzJdWzo0MF0pCiAgICAgICAgICAgIHN0W3RbMl1dID0gaW50KHRpbWUudGltZSgpKQogICAgICAgICAgICBjb250aW51ZQogICAgICAgIGhpdCA9IG5leHQoKHcgZm9yIHcgaW4gYmFuX3dvcmRzIGlmIHcgaW4gdFsyXSksICIiKQogICAgICAgIGlmIGhpdDoKICAgICAgICAgICAgcHJpbnQoIiAgW+eDreamnF0g6Lez6L+H5pWP5oSf6K+NKCIgKyBoaXQgKyAiKToiLCB0WzJdWzo0MF0pCiAgICAgICAgICAgIHN0W3RbMl1dID0gaW50KHRpbWUudGltZSgpKQogICAgICAgICAgICBjb250aW51ZQogICAgICAgIHBvb2wuYXBwZW5kKHQpCiAgICBob3Rfc2F2ZV9zdGF0ZShzdCkKICAgIGlmIG5vdCBwb29sOgogICAgICAgIHJldHVybiAwCiAgICBxdWFsaWZpZWQgPSBbdCBmb3IgdCBpbiBwb29sIGlmIHRbMF0gPj0gbWluX2ZpcmVdCiAgICBpZiBxdWFsaWZpZWQ6CiAgICAgICAgcG9vbCA9IHF1YWxpZmllZCAgICMg6L+Y5pyJ6L+e54Gr6K+d6aKY5rKh5YaZ5pe25Y+q5YaZ6L+e54Gr55qEOyDov57ngavnmoTlhajlhpnlrozkuobmiY3mjInlkI3mrKHlhZzlupXlhpnmlrDor53popgKICAgIHBvb2wgPSBzb3J0ZWQocG9vbCwga2V5PWxhbWJkYSB0OiAoLXRbMF0sIHRbMV0pKQogICAgZG9uZV9uID0gMAogICAgZm9yIGZpcmUsIHJhbmssIHRvcGljLCBsYWJlbCBpbiBwb29sOgogICAgICAgIGlmIGRvbmVfbiA+PSBwZXI6CiAgICAgICAgICAgIGJyZWFrCiAgICAgICAgcHJpbnQoIiIpCiAgICAgICAgcHJpbnQoIj4+PiDng63mppzoh6rliqjkuozliJsgWyIgKyAoKCLngasiICsgc3RyKGZpcmUpICsgIui9riIpIGlmIGZpcmUgZWxzZSAi5paw5LiK5qacIikgKyAoKCLjgIEiICsgbGFiZWwpIGlmIGxhYmVsIGVsc2UgIiIpICsgIl06IiwgdG9waWNbOjUwXSkKICAgICAgICB0cnk6CiAgICAgICAgICAgIHJld3JpdGVfaG90X3RvcGljKGNmZywgdG9waWMpCiAgICAgICAgICAgIHN0W3RvcGljXSA9IGludCh0aW1lLnRpbWUoKSkKICAgICAgICAgICAgaG90X3NhdmVfc3RhdGUoc3QpCiAgICAgICAgICAgIGRvbmVfbiArPSAxCiAgICAgICAgZXhjZXB0IEFJQnVzeSBhcyBlOgogICAgICAgICAgICBwcmludCgiICIsIGUsICIo54Ot5qac5LqM5Yib55WZ5Yiw5LiL5LiA6L2u5YaN6K+VKSIpCiAgICAgICAgICAgIGJyZWFrCiAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgICAgICBwcmludCgiICDng63mppzov5nnr4flh7rkuobpl67popgsIOiusOi0pui3s+i/hzoiLCBlLl9fY2xhc3NfXy5fX25hbWVfXywgc3RyKGUpWzo4MF0pCiAgICAgICAgICAgIHN0W3RvcGljXSA9IGludCh0aW1lLnRpbWUoKSkKICAgICAgICAgICAgaG90X3NhdmVfc3RhdGUoc3QpCiAgICAgICAgICAgIGRvbmVfbiArPSAxCiAgICByZXR1cm4gZG9uZV9uCgoK'),
    ('# hotstyle1', 'GEN_HOT_SYSTEM = (', 'def rewrite_hot_topic(cfg, topic):', 'IyBob3RzdHlsZTEKR0VOX0hPVF9TWVNURU0gPSAoCiAgICAi5L2g5piv5LuK5pel5aS05p2h6LWE5rex6K+E6K6657yW6L6RLCDkuJPlhpkn54Ot54K56Kej6K+7J+aWh+eroDog5LiN5piv5aSN6L+w5paw6Ze7LCDogIzmmK/luK7or7vogIXmiorkuIDkuKrng63pl6jor53popjnnIvmh4LjgIHnnIvpgI/jgIIiCiAgICAi5L2g5Lya5pS25Yiw5LiA5Liq5aS05p2h54Ot5qac6K+d6aKY5qCH6aKYLCDmiYvph4zmsqHmnInljp/mlofntKDmnZAsIOaJgOS7peS6i+Wunue6quW+i+aYr+acgOmrmOS8mOWFiOe6pzog5Y+q5YaZ6IO95LuO6L+Z5Liq6K+d6aKY5qCH6aKY5ZKM5YWs5byA5bi46K+G56Gu6K6k55qE5LqL5a6eOyAiCiAgICAi5YW35L2T57uG6IqCKOaVsOWtly/kurrlkI0v5LqL5Lu257uP6L+HKeS4gOW+i+eUqCfmja7miqXpgZMnJ+WFrOW8gOi1hOaWmeaYvuekuicn55uu5YmN5bCa5peg5a6a6K66J+i/meexu+ivtOazleW8seWMliwg5a6B5bCR5Yu/57yWLCDmi7/kuI3lh4bnmoTkuIDlvovkuI3lhpnjgIIiCiAgICAi5paH56ug5oyJ6L+Z5Liq57uT5p6E5YaZLCDkuIDmrrXkuIDkuKrlsYLmrKE6ICIKICAgICLnrKzkuIDmrrXkuovku7bpkqnlrZA6IOebtOaOpeaKiuivnemimOmHjOacgOaKk+S6uueahOeCueOAgeacgOaEj+WklueahOe7k+aenOaRhuWHuuadpSwg57uT6K665YWI6KGMLCDnpoHmraIn5o2uWFjmiqXpgZMnJ+i/keaXpSfov5nnsbvlvIDlpLQ7ICIKICAgICLnrKzkuozmrrXog4zmma86IOeUqOWkp+eZveivneiusua4hei/meS6i+eahOWJjeWboOWQjuaenOOAgeadpem+meWOu+iEiSwg6K6p5a6M5YWo5rKh5ZCD6L+H55Oc55qE6K+76ICF5Lmf6IO955yL5oeCOyAiCiAgICAi56ys5LiJ5q615ZKM56ys5Zub5q616KeC54K5KOW/hemhu+aLhuaIkOS4pOauteWGmei2syk6IOesrOS4ieauteWIhuaekOS4uuS7gOS5iOS8mui1sOWIsOi/meS4gOatpeOAgeiDjOWQjuaYr+S7gOS5iOefm+ebvjsg56ys5Zub5q616K6y6LCB5Y+X55uK6LCB5aS055a844CB5ZCE5pa56YO95Zyo55uY566X5LuA5LmIOyDop4LngrnopoHpspzmmI7kvYbkuI3lgY/mv4AsIOS4jeWSjOeogOazpTsgIgogICAgIuesrOS6lOauteS4reWbveinhuinkijnoazopoHmsYIpOiDorrLov5nkuovot5/kuK3lm73miJblkrHku6zmma7pgJrkurrmnInku4DkuYjlhbPns7vjgIHmnInku4DkuYjlgLzlvpflgJ/pibTmiJborabmg5XnmoTlnLDmlrk7IOWunuWcqOayoeacieebtOaOpeWFs+iBlOaXtiwg5bCx5YaZ5pmu6YCa5Lq655yL5oeC6L+Z57G75LqL5pyJ5LuA5LmI5Y+C6ICD5Lu35YC8LCDkuI3orrjnoazmia87ICIKICAgICLnrKzlha3mrrXokL3liLDmma7pgJrkuro6IOi/meS6i+WvueaZrumAmuS6uueahOmSseWMhS/lt6XkvZwv55Sf5rS76YCJ5oup5pyJ5LuA5LmI5a6e6ZmF5Y+C6ICDLCDnu5nkuIDkuKTmnaHog73luKbotbDnmoTmg7Pms5U7ICIKICAgICLmnIDlkI7kuIDmrrXmlLblsL46IOS4gOS4pOWPpeaAu+e7kywg5pyr5bC+5bim5LiA5Y+l6Ieq54S255qE5LqS5Yqo5o+Q6ZeuKOWDj+i3n+ivu+iAheiBiuWkqSksIOemgeatoiflhbPms6jmiJEv54K56LWeL+i9rOWPkSfov5nnsbvkuZ7msYLlvI/lrZfnnLzjgIIiCiAgICAi5YWo5paHMTAwMC0xMjAw5a2XLCDoh7PlsJE35Liq6Ieq54S25q61LCDmr4/mrrUxMDAtMTgw5a2XLCDkuKXnpoHmiorlh6Dnmb7kuKrlrZfmjKTmiJDkuIDkuKrotoXlpKfmrrXokL07IOWtl+aVsOW/hemhu+WGmeWknywg5a6B5Y+v5oqK6KeC54K55q615YaN5ouG5LiA5bGC5Lmf5LiN6KaB5YG35oeS5YaZ55+t44CCIgogICAgIui+k+WHuue6r+aWh+acrCwg56aB5q2i5Lu75L2VTWFya2Rvd27nrKblj7c6IOS4jeiuuOeUqCoq5Yqg57KXKirlkowqKuaYn+WPtyoq44CB5LiN6K6455SoI+S6leWPt+agh+mimOOAgeS4jeiuuOeUqCAtIOWIl+ihqOespjsg5YWo5paH566A5L2T5Lit5paH44CCIgopCgpHRU5fSE9UX1VTRVJfVE1QTCA9ICIiIgrng63mppzor53popg6IHt0b3BpY30KCuivt+S4peagvOi+k+WHukpTT04o5LiN6KaB5aSa5L2Z5paH5a2XKSwg5qC85byPOgp7ewogICJ0aXRsZXMiOiBbCiAgICB7eyJzdHlsZSI6ICLmlbDlrZflj43lt64iLCAidGl0bGUiOiAi5ZCr5YW35L2T5pWw5a2X5oiW5by654OI5a+55q+U55qE5qCH6aKYLCDplb/luqblsL3ph4/lhpnliLAyNy0yOeWtlyJ9fSwKICAgIHt7InN0eWxlIjogIuWPjemXrumSqeWtkCIsICJ0aXRsZSI6ICLorqnkurrlv4Pph4zlkq/lmZTkuIDkuIvnmoTlj43pl67lj6Uo5b+F6aG75Lul77yf57uT5bC+KSwg6ZW/5bqm5bC96YeP5YaZ5YiwMjctMjnlrZcifX0sCiAgICB7eyJzdHlsZSI6ICLmgqzlv7Xku6PlhaUiLCAidGl0bGUiOiAi5oqK6K+76ICF5ou96L+b5LqL5oOF6YeM55qE5oKs5b+15byP5qCH6aKYLCDplb/luqblsL3ph4/lhpnliLAyNy0yOeWtlyJ9fQogIF0sCiAgImJvZHkiOiAiMTAwMC0xMjAw5a2X55qE6Kej6K+75q2j5paHLCDoh7PlsJE35Liq6Ieq54S25q61LCDmjIkn5LqL5Lu26ZKp5a2QLT7og4zmma8tPuingueCueS4pOautS0+5Lit5Zu96KeG6KeSLT7mma7pgJrkurrlj4LogIMtPuaUtuWwvuaPkOmXrifnmoTpobrluo/lhpksIOavj+autTEwMC0xODDlrZciCn19CgrmoIfpopjop4TliJk6IOS4ieS4quWAmemAieS4ieenjemSqeWtkOmjjuagvDsg6Iez5bCRMeS4quaYr+WPjemXruWPpSjku6Un77yfJ+e7k+Wwvik7IOavj+S4quebruaghzI3LTI55a2XKOiLseaWh+Wtl+avjS/mlbDlrZfnrpfljYrkuKrlrZcpLCDlsJHkuo4yNeWtl+S4jeWQiOagvCwg6LaF6L+HMzDlrZfkvZzlup87IOS4peemgeeUqCfkuJPlrrbnp7Av5LiT5a62L+S4muWGheS6uuWjqy/mnLrmnoTnp7Av56CU56m25Y+R546wL+WkluWqkifov5nnsbvlrZfmoLflvIDlpLTmiJbotK/nqb/moIfpopgsIOS5n+S4jeimgSfov5nliLDlupXmhI/lkbPnnYDku4DkuYgn6L+Z56eN5aWX6K+d6IWUOyDmoIfpopjopoHlg4/mma7pgJrkurrogYrlpKnml7bnnJ/og73or7Tlh7rlj6PnmoTlpKfnmb3or50sIOmdoOaCrOW/tS/lj43lt64v5YiH6Lqr5Yip5a6z5Yu+5Lq6LCDkuIDnnLznnIvlsLHmg7Pngrnov5vmnaU7IOagh+mimOmHjOWPquWFgeiuuOeUqOivnemimOagh+mimOWSjOW4uOivhumHjOW3suacieeahOS/oeaBrywg5LiN6K6457yW6YCg5pWw5a2XOyDkuI3nlKgn6ZyH5oOKL+mHjeejhS/mg4rlkYYv6YCf55yLL+WImuWImifnrYnmoIfpopjlhZror43jgIIK5q2j5paH6KeE5YiZOiDlj6rlhpnor53popjmoIfpopjog73noa7orqTnmoTkuovlrp4r5YWs5byA5bi46K+G57qn5Yir55qE6IOM5pmvLCDlhbfkvZPnu4boioLnlKgn5o2u5oql6YGTL+WFrOW8gOi1hOaWmeaYvuekuiflvLHljJYsIOWugeWwkeWLv+e8ljsg6KeC54K55q616KaB5pyJ6Ieq5bex55qE5Yik5patOyDkuK3lm73op4bop5LmrrXlv4XpobvlhpksIOi/meaYr+i/meevh+aWh+eroOWSjOaZrumAmue8luivkeeov+acgOWkp+eahOWMuuWIqzsg5YWo5paH5b+F6aG75YaZ5ruhMTAwMOWtl+S7peS4iiwg5q616JC95b+F6aG75YiG6LazN+auteS7peS4iuOAgiIiIg=='),
    ('# hotstyle2', '    image_paths = []', '    path = save_article(cfg, "热榜二创"', 'ICAgICMgaG90c3R5bGUyCiAgICBpbWFnZV9wYXRocyA9IFtdCiAgICB0cnk6CiAgICAgICAgZm9yIF8gaW4gcmFuZ2UoMyk6CiAgICAgICAgICAgIHAgPSBhaV9pbWFnZV9nZW4oY2ZnLCBhaV9wcm9tcHRfbmV3cyh0aXRsZXMsIGJvZHkpKQogICAgICAgICAgICBpZiBwOgogICAgICAgICAgICAgICAgaW1hZ2VfcGF0aHMuYXBwZW5kKHApCiAgICAgICAgaWYgaW1hZ2VfcGF0aHM6CiAgICAgICAgICAgIHByaW50KCIgIEFJ5Lu/55yf6YWN5Zu+5bey5bCx57uqOiIsIGxlbihpbWFnZV9wYXRocyksICLlvKAiKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIHByaW50KCIgIOmFjeWbvueUn+aIkOWksei0pSjkuI3lvbHlk43lh7rnqL8pOiIsIGUp'),
]


def main():
    p = Path(__file__).resolve().parent / 'news_pipeline.py'
    if not p.exists():
        print('[停] 没找到 news_pipeline.py, 请把本文件放在 D:' + chr(92) + 'autotrade 下再运行')
        return
    orig = p.read_text(encoding='utf-8')
    try:
        compile(orig, 'news_pipeline.py', 'exec')
    except SyntaxError as e:
        lines = orig.split(chr(10))
        ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
        print('[停] 原 news_pipeline.py 本身就编译不过, 行', e.lineno, repr(ln))
        return
    if '# hotloop1' not in orig:
        print('[停] 请先运行 fix_hotloop.py 再运行本补丁')
        return
    if 'GEN_HOT_SYSTEM' not in orig:
        print('[停] 请先运行 fix_newshot.py 再运行本补丁')
        return
    t = orig
    changed = 0
    for mark, start, end, b64 in PAYLOADS:
        if mark in t:
            print('[OK]', mark[2:], '已打过, 跳过')
            continue
        new = base64.b64decode(b64).decode('utf-8').strip(chr(10))
        lines = t.split(chr(10))
        i1 = -1
        i2 = -1
        for i, ln in enumerate(lines):
            if ln.startswith(start) and i1 < 0:
                i1 = i
            if ln.startswith(end) and i2 < 0:
                i2 = i
        if i1 < 0 or i2 < 0 or i2 <= i1:
            print('[停] 没找到替换边界:', start, '->', end, ' (news_pipeline.py 版本不对?)')
            return
        t = chr(10).join(lines[:i1]).rstrip() + chr(10) + chr(10) + chr(10) + new.strip(chr(10)) + chr(10) + chr(10) + chr(10) + chr(10).join(lines[i2:])
        changed += 1
        print('[补丁]', mark[2:], '已替换:', start)
    if changed == 0:
        print('[完成] 全部补丁都已打过, 无需操作')
        return
    try:
        compile(t, 'news_pipeline.py', 'exec')
    except SyntaxError as e:
        lines = t.split(chr(10))
        ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
        print('[停] 打补丁后编译失败, 已放弃写盘. 行', e.lineno, repr(ln))
        return
    bak = p.with_name(p.name + '.bak_hotban' + str(int(time.time())))
    bak.write_text(orig, encoding='utf-8')
    p.write_text(t, encoding='utf-8')
    print('[备份] 原文件存为', bak.name)
    print('[完成] 直接重跑 python ./news_pipeline.py: 军事时政话题自动跳过,')
    print('       热榜文章标题大白话化/正文1000字以上7段/每篇3张配图')


if __name__ == '__main__':
    main()
