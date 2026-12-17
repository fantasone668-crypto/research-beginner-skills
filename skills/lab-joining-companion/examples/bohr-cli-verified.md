# 玻尔 CLI 实测记录（2026-12-17）

- 环境：bohr-cli 3.1.0（npm @dptech-corp/bohr-cli），作者账号授权登录，bohr doctor 认证通过。
- 命令：bohr paper search "functional membrane sensing self-assembly smart catalytic membrane recent progress" --word "functional membrane" --word "smart membrane" --size 3 --type 0 --yes -o json
- 结果：返回 3 篇真实文献（含 DOI 与中英文摘要），首篇为综述 Recent research progress on the stimuli-responsive smart membrane: A review（Nanotechnology Reviews, 2023, DOI 10.1515/ntrev-2022-0538），适合作为入门阅读顺序的第一篇。
- 计费：普通档 0.05 元/次，走光子通道扣费（bohr billing pricing --resource paper 核实）。
