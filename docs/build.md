# 构建 / 复现

v1.0 的合并（苹方 UI + SF Pro + 各补字来源）是基底，保存在 git 历史的 `ad938e1` 提交中；v1.1 的修复全部由 `build/` 中的脚本完成，可完整复现：

```bash
pip install fonttools uharfbuzz numpy brotli freetype-py   # freetype-py 仅 build/shs_select.py 需要
sudo apt install p7zip-full opentype-sanitizer      # 7z 解包 DMG；ots-sanitize 校验
build/fetch_sources.sh        # 下载苹方 UI(VF)、SF Pro.dmg、MiSans 全家桶、思源黑体 VF 并解包到 sources/
build/build.sh                # 生成 "PingFang-SF Medium.ttf" 并运行全部校验
```

流程：

1. `step2_sf_vf.py`：选出基底中 SF 结构的拉丁/希腊/西里尔码位，从 SF Pro 子集化（含特性闭包），缩放 UPEM 2048→1000，在 15 个目标位置实例化（opsz=17；wght 映射拟合苹方 UI 内置拉丁：100→236 … 500→540 … 900→1000；wdth 不变），再用 `varLib` 重建为目标坐标系下的可变字体。
2. `step3_misans_vf.py`：同样方式把 9 个 MiSans 可变字体在 9 个字重位置实例化并重建（MiSans 150/200/250/330/380/520/630/680/700 ↔ 100…900）。
3. `step4_integrate.py`：
   - 用轮廓哈希把苹方 UI TC 的字形对应到基底字形，子集化苹方 GSUB（vert/locl/fwid/hwid/pwid/nalt）并补入缺失的 822 个竖排/地区字形（含 gvar）；
   - 用重建结果替换 SF（1,687 个）/ MiSans（1,578 个）字形的轮廓与 gvar，并补入 SF 的 1,436 个、MiSans 的 3,399 个替代/连字/组件字形；
   - `layout_merge.py` 把各来源的 GSUB / GPOS / GDEF（含 GDEF ItemVariationStore、MarkAttachClass、MarkGlyphSets、高棉文 FeatureVariations）合并为一套，`layout_sort.py` 按目标字形 ID 重排所有 Coverage 及并行数组；
   - 修正 8,049 个纵向前进宽度为 0 的字形（vmtx）、把 7 个带三次曲线标志的字形转为二次曲线、由 gvar 重建 HVAR。
4. `step5_finalize.py`：中英文名称；`name` 表 ID 0/7/8/9/10/11/12/13/14 的版权、商标、制作者、说明与许可（英文 + zh-CN + zh-TW）；命名实例的 PostScript 名；head.yMin/yMax（保持苹方原值 −232/902）。
5. `step6_notdef_metrics.py`（v1.1.1）：从苹方 UI TC 复制其 `.notdef`（方框内一个圆环，含 gvar，笔画随字重变化、宽度随字宽 800/1000/1200 变化，HVAR/vmtx 同步）；取消 13 个空白爪哇文占位码位；TH-Hak 中 36 个按 255/256 宽度绘制的扩展 B 汉字前进宽度 996→1000；16,907 个纵向前进为 500 的导入字形改为 1000（原点 860，与苹方一致）；按实际轮廓重算 head.xMin/xMax、hhea、vhea、maxp 与 OS/2.xAvgCharWidth（行高相关的 ascender/descender/lineGap/winAscent/winDescent 不变）。
6. `step7_shs_vf.py`（v1.2.0）：`build/data/shs_vf_glyphs.tsv` 列出的 759 个字形原位替换为思源黑体 2.005 可变字体（Adobe，glyf 格式，UPEM 1000）中同一字符、同一地区写法的字形——字形 ID、cmap、GSUB/GPOS 引用不变，字形总数不增加。思源黑体只有 ExtraLight / Heavy 两个母版（轮廓 = EL + t·(Heavy−EL)），按笔画粗细拟合得出 t 在本字体归一化坐标上两段线性：wght 100 → t = −0.063、500 → 0.519、900 → 0.985，因此每个字形只需与苹方相同的两组 gvar 数据（wght −1 与 +1），字宽轴不影响这些字形。前进宽度不变，但 5 个思源比例宽度的字形（⁇ ⁈ ⁉ 🄯 🅬）的宽度随字重变化，写入 HVAR；lsb = xMin，vmtx 按 VORG − yMax 重算。清单由 `build/shs_select.py` 生成：对每个静态且思源黑体也有的码位，在 wght 250–900 下栅格化思源的各地区写法（JAN 默认及 ZHS/ZHT/ZHH/KOR `locl`）与现有字形比较，IoU ≥ 0.9、外框偏差 ≤ 8 单位、面积误差 < 5%、且思源字形本身可变者入选（现有字形实为 TH-Hak 收录的思源黑体约 Regular 字重，按 256 单位网格重新量化过）。
7. `step8_cleanup.py`（v1.2.0）：
   - 取消 SF Symbols 私用区 U+100000–1042F5 的 8,329 个映射，只能经由它们到达的字形（含 GSUB 替代字形与仅作组件的字形）随后被清除；U+F8FF 及其余 BMP 私用区不变；
   - 取消 `data/emoji_presentation_unmap.txt` 中 65 个 Emoji_Presentation=Yes 字符的映射（Unicode 17 `emoji-data.txt`），仍被其他字符引用的字形保留（例如苹方 `nalt` 中 可→🉑 等 5 个）；
   - 合并完全相同的字形：轮廓、全部轴的 gvar、前进宽度/lsb、vmtx/VORG、HVAR、GDEF 类别与标记集均相同，且在每个 GSUB/GPOS 查找表中可互换（覆盖表、类定义、替换输入、连字组件位置、上下文规则位置、字距对/类、锚点均一致）才合并，否则跳过；cmap、组件引用与 GSUB 输出改指向保留字形；
   - 新增 U+20C1（SF Pro `riyalsaudisign`）与 U+20C0（SF Pro 西里尔 С + 按该母版 SF Pro 下划线粗细与位置绘制的横线，按国家银行“大写 С 加下划线”的定义构造），两者与 step2 同样在 15 个母版位置生成，随字重与字宽变化；新增零宽空字形 `ignorable.zw` 映射 371 个尚未映射的默认可忽略字符（FE00–FE0F、E0100–E01EF、180B–180F、2061–2064、2066–2069、061C、E0001、E0020–E007F、115F/1160/3164/FFA0）；
   - 由 gvar 重建 HVAR，再用 fontTools subsetter（全部脚本与特性、GSUB 闭包、组件闭包）清除所有无法到达的字形，包括 v1.0 遗留、无任何查找表引用的约 1,270 个阿拉伯文字形；
   - 统计写入 `build_work/step8_report.json`。
8. `step9_fill.py`（v1.2.0）：`gen_fill_specs.py` 把按频率排名的补字计划 `data/fillplan.json` 拆成每个源字体一个“部件”（`data/fill_sources.json`；`data/fill_trim.json` 记录为恰好凑满 65,535 而去掉的最低排名逐字项）。`fill_parts.py` 把每个部件子集化（含 GSUB 闭包），缩放到 UPEM 1000，可变来源在 wght 100/500/900 对应的源字重实例化后在目标归一化坐标上重建为可变字体（Apple SF 系列沿用 SF Pro 的字重对应，opsz 17；CFF2 的 SF India 三个母版联合转换为兼容的二次曲线），静态来源保持静态。`step9_fill.py` 把部件追加为新字形（轮廓、gvar、前进宽度、lsb = xMin、vmtx = 1000 / VORG − yMax），只为尚未映射的码位加 cmap，有排版规则的文字把部件的 GSUB/GPOS/GDEF 挂在该文字自己的脚本标签下；字体原有排版表作为第一个来源原样保留（含 FeatureVariations）。为使 (3,1) 格式 4 cmap 不超过 64 KB（原已 64,982 字节），按“首个映射码位”的顺序重新编号字形（字形名与所有表的内容不变），格式 4 降到约 24 KB。最后由 gvar 重建 HVAR、重算全局度量（head.yMin/yMax 仍固定为 −232/902）。
10. `build_v122.sh`（v1.2.2）：`step12_fix_composites.py` 在已签名的 v1.2.0 字体上修正 15 个复合字形（6 个高棉文、9 个缅甸文；step9 重新编号字形时它们还未解码，组件指向了扩展 B 汉字，正确组件见 `data/composite_fix_v122.json`，按轮廓与 v1.1.1 对应），版本号改为 1.202，再按 v1.2.1 的流程生成其余三个版本。同一问题也出现在 step10（Apple 版 286 个蒙古文复合字形）与 step11（SC 版 GSUB/GPOS/GDEF 未解码就重新编号，冒号、询、诣等指错字形）；现在 `step4_integrate.Target` 与 `step8_cleanup` 读入字体后先解码全部字形，`step11_sc.py` 先解码全部表，再改字形顺序。
9. `build_v121.sh`（v1.2.1）：在 v1.2.0 字体上生成另外三个版本：`step10_apple.py` 把苹果字体也有的码位换成苹果字形（不够位置时按 `data/apple_trim.json` 删去最低排名的补字），`step11_sc.py` 把 9,373 个汉字换成苹方 UI SC 的写法并改为独立字体族名。
11. 校验：`ots-sanitize`、`validate_font.py`（fontTools 完整读写往返、gvar glyphCount、wght=100/900 静态实例化）、`validate_shaping.py`（HarfBuzz 与各源字体逐字形比对，见下）；`compare_shaping.py OLD NEW` 可对新旧两版逐字形比较轮廓、前进宽度与偏移（不依赖字形 ID）。

`validate_fill.py`（v1.2.0）检查字形数恰为 65,535、U+F8FF 与 118 个 BMP 私用区映射保留、计划内码位全部映射到非空字形，并用 HarfBuzz 在 wght 100/500/900 下逐簇比对 30 个新增部件的样例在合并字体与部件字体中的轮廓、前进宽度与偏移。

另外 `extract_apple_fonts.sh` 可从任意 Apple 字体 DMG 中提取 TTF/OTF；`merge_arabic_gsub.py` 是独立的小工具，把阿拉伯文排版规则**合并**（而非替换）进其他字体。

## 校验结果

各版本的校验结果见对应的 [发布说明](https://github.com/Juwan-Hwang/PingFang-SF/releases)。

