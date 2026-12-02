# آزمایشگاه معماری کامپیوتر با gem5

[English](README.en.md)

در ۲۶ مدل آموزشی می‌توانید با تغییر JSON یا فرم، آزمایش‌های کش، خط لولهٔ پردازنده، چند‌هسته‌ای، همدوسی Ruby و شبکهٔ Garnet و انرژی را روی gem5 اجرا کنید. آزمایشگاه برای هر اجرا آمار خام، جدول CSV، نمودار SVG و گزارش PDF فارسی یا انگلیسی می‌سازد. برای کلاس، ویزارد یک محیط محلی در مرورگر باز می‌کند. برای توسعه، همان مدل‌های سخت‌افزاری را می‌توانید مستقیماً با کتابخانهٔ استاندارد gem5 اجرا کنید.

در کارگاه کش می‌توانید اندازهٔ خط، ظرفیت، تعداد راه‌ها و بافرهای نوشتن را تغییر دهید. در کارگاه RAM می‌توانید نوع DDR، تعداد کانال، ظرفیت و سیاست ردیف را انتخاب کنید. صفحهٔ نتایج برای هر جفت حالت، تنظیمات متفاوت، نمودارها، شتاب و اختلاف شمارنده‌ها را نشان می‌دهد. مرجع می‌تواند از اجرای قبلی همان درس انتخاب شود. [راهنمای مقایسه](student_lab/README.md#خواندن-و-بازتولید-نتیجه)

## دریافت و راه‌اندازی

از بخش **Releases → Latest** در GitHub فایل مناسب دستگاهتان را بگیرید. اگر یک ساخت RISC-V یا ALL از gem5 نسخهٔ ۲۶ یا جدیدتر دارید، بستهٔ «اتصال» کافی است. [آخرین انتشار](../../releases/latest)

| محیط | اتصال به gem5 موجود | نصب روی سیستم تازه |
|---|---|---|
| ویندوز ۱۰ یا ۱۱ با WSL2 | [Gem5-Lab-Connect.exe](../../releases/latest/download/Gem5-Lab-Connect.exe) | [Gem5-Lab-Setup.exe](../../releases/latest/download/Gem5-Lab-Setup.exe) |
| Ubuntu یا ترمینال WSL2 | [Gem5-Lab-Connect.run](../../releases/latest/download/Gem5-Lab-Connect.run) | [Gem5-Lab-Linux.run](../../releases/latest/download/Gem5-Lab-Linux.run) |

در ویندوز فایل EXE را باز کنید. در Ubuntu فایل انتخاب‌شده را با `bash` اجرا کنید. ویزارد با سه آزمایش Hello، کش L1 و پایپ‌لاین O3 نصب را بررسی می‌کند. بستهٔ کامل سورس gem5 را همراه دارد. اگر دستگاه به ساخت محلی نیاز داشته باشد، حداقل ۸ گیبی‌بایت فضای آزاد در فایل‌سیستم لینوکس لازم است. جزئیات نصب WSL، انتخاب شبیه‌ساز و محل نگهداری نتایج در [راهنمای دانشجو](student_lab/README.md) آمده است.

| برای این کار | فایل ریلیز |
|---|---|
| اجرای آزمایشگاه با Python 3.10+ کنار gem5 موجود | [بستهٔ سبک دانشجو](../../releases/latest/download/gem5-student-lab.zip) |
| اجرای پیکربندی‌های Python و تغییر بنچمارک‌های C با gem5 | [سورس مثال‌های کتابخانهٔ استاندارد](../../releases/latest/download/gem5-stdlib-examples.zip) |
| بازبینی اندازه‌گیری‌های این نسخه در مسیرهای اصلی `results/` | [داده‌های آزمایش](../../releases/download/v0.1.0/gem5-experiment-results.tar.gz) |
| بررسی صحت فایل‌های دریافتی با SHA-256 | [SHA256SUMS](../../releases/latest/download/SHA256SUMS) |

![میز آزمایش با تنظیم عرض نهایی‌سازی دستور روی ۴، ۸ و ۱۶](docs/images/gem5-workspace.png)

## اجرای کد با gem5 خودتان

فایل `gem5-stdlib-examples.zip` را استخراج کنید و از داخل پوشهٔ `gem5-stdlib-examples` فرمان زیر را اجرا کنید. `GEM5_ROOT` را به درخت ساخت خودتان تغییر دهید. نمونه، Hello را روی یک هستهٔ RISC-V با فرکانس ۱ گیگاهرتز اجرا می‌کند.

```bash
export GEM5_ROOT=/path/to/gem5
"$GEM5_ROOT/build/RISCV/gem5.opt" --outdir=results/hello configs/basic/hello.py \
    --isa riscv --binary "$GEM5_ROOT/tests/test-progs/hello/bin/riscv/linux/hello"
```

خروج موفق با `code=0` مشخص می‌شود و آمار در `results/hello/stats.txt` قرار می‌گیرد. راهنمای همراه بسته، مقایسهٔ کش‌های ۱۶ و ۳۲ KiB و استفاده از یک برنامهٔ RISC-V دلخواه را هم نشان می‌دهد. [راهنمای مثال‌ها](docs/gem5-stdlib/README.md)

## کار از روی مخزن

کلون عادی برای مطالعهٔ کد، گزارش‌ها و استفاده از شبیه‌ساز موجود کافی است. برای اجرای رابط دانشجو در Ubuntu یا WSL، مسیر لینوکسی `gem5.opt` را معرفی کنید.

```bash
python3 student_lab/lab.py doctor --gem5 /path/to/gem5.opt
python3 student_lab/lab.py serve --gem5 /path/to/gem5.opt
```

برای ساخت موتور مرجع، از ریشهٔ مخزن زیرماژول `gem5/` را دریافت کنید. این زیرماژول به کامیت `fed0e07e930f` از `v26.0.0.0` متصل است. در Ubuntu با ابزارهای ساخت، SCons، m4، سرآیندهای Python و zlib می‌توانید نسخهٔ RISC-V را بسازید. مراحل نصب پیش‌نیازها در [راهنمای نصب](docs/Gem5_Installation_Guide_FA.md) آمده است.

```bash
git submodule update --init --depth 1 gem5
bash scripts/check_environment.sh
GEM5_JOBS=2 bash scripts/build_gem5.sh
bash scripts/run_hello.sh RISCV
```

## نتایج پنج فاز آزمایشگاه

جدول زیر آزمایش‌های انجام‌شده تا ۲ دسامبر ۲۰۲۶ را نشان می‌دهد. گزارش هر فاز فرمان بازتولید، شرایط اندازه‌گیری و مسیر دادهٔ خام را دارد.

| فاز | نتیجهٔ قابل بررسی | گزارش |
|---|---|---|
| ۱. نصب و اعتبارسنجی | ساخت RISC-V از سورس gem5 نسخهٔ 26.0.0.0، اجرای Hello World و آزمون حافظه | [گزارش نصب](docs/Installation_Report_FA.md) و [راهنمای Word](docs/Gem5_Installation_Guide_FA.docx) |
| ۲. حافظه و کش | ۶۶ اجرای ظرفیت و پیش‌واکشی، ۵۴ اجرای حلقهٔ اصلی و ۱۸ اجرای ظرفیت MSHR. در بازهٔ ۸ تا ۳۲ ورودی هیچ انسدادی به‌علت اتمام MSHR ثبت نشد. | [گزارش حافظه و کش](docs/Phase02_L1D_Capacity_Report_FA.md) |
| ۳. پردازنده و خط لوله | ۵۴ اجرای اصلی برای مقایسهٔ مدل پردازنده و تغییر IQ، LQ، ROB، عرض صدور و عرض commit. افزایش عرض commit از ۸ به ۱۶ زمان دو الگو را برابر نگه داشت و در تصادفی یک چرخه صرفه‌جویی کرد. | [گزارش خط لوله](docs/Phase03_CPU_Pipeline_Report_FA.md) |
| ۴. چند‌هسته‌ای | ۹ اجرای مقیاس‌پذیری و ۳ کنترل ظرفیت L2. چهار هسته در کار ۶۴ KiB با کش گرم به شتاب ۳٫۸۶۴ تا ۳٫۸۷۴ برابر رسیدند. | [گزارش چند‌هسته‌ای](docs/Phase04_Multicore_Report_FA.md) |
| ۵. کارایی، توان، انرژی و مساحت | مقایسهٔ مدل CACTI برای L1D با ۱۶ و ۳۲ KiB و برآورد مستقل DRAMPower برای ۹ حالت عرض commit. دامنه و فرض‌های هر مدل کنار اعداد ثبت شده است. | [گزارش کارایی و انرژی](docs/Phase05_Performance_Power_Energy_Area_FA.md) |

در فاز ۳، اسکریپت اجرا مستقیماً از باینری بایگانی‌شدهٔ فاز ۲ استفاده می‌کند. در بازساخت کنترل، تمام بخش‌های کد و دادهٔ بارگذاری‌شونده و شناسهٔ ساخت ELF با آن باینری برابر بودند. تفاوت هش کل فایل در بازساخت به نام موقت فایل شیء در `.strtab` محدود بود.

گزارش یکپارچهٔ پنج فاز و اسلایدهای ارائه نیز در مخزن هستند. [گزارش PDF](docs/Gem5_Final_Report_FA.pdf) · [گزارش Word](docs/Gem5_Final_Report_FA.docx) · [ارائهٔ PowerPoint](docs/Gem5_Final_Presentation_FA.pptx)

## فایل‌های حجیم و انتشار نسخهٔ بعد

کد، گزارش‌های نهایی و پنج برنامهٔ کوچک RISC-V که درس‌ها به آن‌ها وابسته‌اند در Git نگهداری می‌شوند. آمار هر اجرا در `results/`، فایل‌های ساخت و نصب در `output/`، لاگ‌ها در `logs/` و ابزارهای محلی در `.local/` روی همان دستگاه نگهداری می‌شوند. برای نگهداری یک دیسک ورودی در مخزن، Git LFS را در همان محیط Git نصب کنید و یک بار `git lfs install --local` را اجرا کنید. الگوهای `.img`، `.qcow2`، `.vhd`، `.vhdx` و `.vmdk` در [تنظیمات LFS](.gitattributes) ثبت شده‌اند.

ویزاردهای ویندوز و لینوکس، ZIP دانشجو و ZIP سورس از یک تگ ساخته می‌شوند. بعد از ثبت تغییرات در `main`، برای نمونه نسخهٔ بعد را از داخل Ubuntu/WSL روی ویندوز بسازید. ساخت EXE از کامپایلر .NET Framework ویندوز استفاده می‌کند. گزینهٔ `--with-results` یک آرشیو جدا از اندازه‌گیری‌های محلی فازهای پروژه به بسته اضافه می‌کند.

```bash
version=v0.3.0
git tag -a "$version" -m "آزمایشگاه gem5 $version"
python3 scripts/build_release.py "$version" --with-results
(cd "output/releases/$version" && sha256sum --check SHA256SUMS)
```

پس از آزمون بسته‌ها، با حسابی که روی مخزن دسترسی انتشار دارد، شاخه و همان تگ را بفرستید و فایل‌های این نسخه را در GitHub Releases منتشر کنید.

```bash
git push --atomic origin main "refs/tags/$version"
gh release create "$version" output/releases/"$version"/* \
    --verify-tag --title "آزمایشگاه gem5 $version" --notes-from-tag
```
