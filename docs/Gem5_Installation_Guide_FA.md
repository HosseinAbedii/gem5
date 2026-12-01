# راهنمای جامع نصب، راه‌اندازی، کامپایل و اجرای اولیه شبیه‌ساز معماری کامپیوتر gem5

این راهنما وضعیت پروژهٔ WSL را از روی فایل‌های محیط، logها، پیکربندی‌های اجرا و آمار واقعی مستند می‌کند. نتیجه‌های عددی فقط به runهای مشخص‌شده در پوشهٔ `results/` مربوط‌اند؛ آن‌ها را به workloadها یا پیکربندی‌های دیگر تعمیم ندهید.

## ۱. معرفی gem5

gem5 یک شبیه‌ساز متن‌باز برای پژوهش در معماری رایانه است. مدل سیستم با پیکربندی Python ساخته می‌شود و مدل‌های CPU، حافظه، کش، دستگاه‌ها و زمان‌بندی رویدادها از SimObjectهای C++/Python تشکیل شده‌اند. بنابراین خروجی gem5 نتیجهٔ پیکربندی و مدل انتخاب‌شده است؛ به‌تنهایی اندازه‌گیری یک پردازندهٔ فیزیکی نیست.

این پروژه از نسخهٔ `v26.0.0.0` استفاده می‌کند. در این نسخه، ساخت به C++20 و Python 3.10 یا جدیدتر نیاز دارد. نسخهٔ RISC-V در این پروژه برای اجرای workloadهای RISC-V در gem5 ساخته می‌شود؛ معماری میزبان WSL در زمان بررسی `aarch64` بود. نام `RISCV` در مسیر build به ISA هدف شبیه‌سازی اشاره دارد، نه معماری میزبان.

## ۲. ساختار کلی gem5

در checkout رسمی داخل پوشهٔ `gem5/`، سورس C++ و تعریف SimObjectها عمدتاً زیر `src/` هستند، پیکربندی‌های نمونه در `configs/` قرار دارند، گزینه‌های ساخت در `build_opts/` هستند و SCons قوانین ساخت را از `SConstruct` و فایل‌های `SConscript` می‌خواند. در این پروژه، فایل‌های آموزشی و workloadها بیرون checkout قرار دارند تا تغییرات پروژه از سورس upstream جدا بمانند.

```mermaid
flowchart LR
  A[configs/basic/*.py] --> B[SimObjectها و اجزای کتابخانهٔ استاندارد]
  B --> C[gem5/build/RISCV/gem5.opt]
  D[برنامهٔ RISC-V] --> C
  C --> E[مدل CPU و کش و حافظه]
  E --> F[results/: config.ini، config.json، stats.txt]
  G[سورس upstream v26.0.0.0] --> H[SCons و کامپایل]
  H --> C
```

مسیرهای پروژه:

| مسیر | کاربرد |
|---|---|
| `gem5/` | checkout رسمی gem5. |
| `configs/basic/` | دو پیکربندی آموزشی پروژه برای hello و آزمایش حافظه/کش. |
| `benchmarks/source/` | سورس C برنامهٔ `memory_bench`. |
| `benchmarks/binaries/` | فایل‌های اجرایی workload. این پوشه مستثنا از Git است. |
| `scripts/` | بررسی محیط، ساخت شبیه‌ساز و benchmark، و راه‌اندازی اجراها. |
| `logs/` | گزارش خام دریافت سورس، نصب وابستگی‌ها، بررسی محیط و تلاش ساخت. |
| `results/` | خروجی‌های ثبت‌شدهٔ hello و دو run حافظه/Cache؛ هر run پوشهٔ پیکربندی، آمار و log جدا دارد. |
| `docs/` | این راهنما، مشخصات محیط و نقشهٔ سورس. |

برای دنبال‌کردن مدل‌های CPU، حافظه، خروجی‌ها و محدودیت‌های توان به [نقشهٔ منبع فارسی](source_map_FA.md) رجوع کنید.

## ۳. مشخصات محیط نصب

مشخصات زیر در `2026-11-28` با `scripts/check_environment.sh` بررسی شده‌اند. گزارش کامل در [Environment_Specifications.md](Environment_Specifications.md) و خروجی خام در [environment_check.log](../logs/environment_check.log) است.

| مورد | مقدار مشاهده‌شده |
|---|---|
| سیستم‌عامل | Ubuntu 24.04.4 LTS (Noble) روی WSL2 |
| کرنل | `Linux 6.6.87.2-microsoft-standard-WSL2` |
| معماری میزبان | `aarch64` / بسته‌های `arm64` |
| پردازندهٔ منطقی | ۸ |
| RAM و swap هنگام بررسی | ۷٫۵ GiB و ۱۱ GiB |
| Python و headerها | Python 3.12.3؛ `Python.h` در `/usr/include/python3.12` |
| کامپایلر | GNU g++ 13.3.0 |
| SCons | 4.11.1 در `.venv/` |
| GNU m4 | 1.4.19 در `.local/root/usr/bin/m4` |
| zlib development | `zlib1g-dev` نسخهٔ `1:1.3.dfsg-3.1ubuntu2.3`، arm64 |
| ابزارهای دیگر | GNU Make 4.3، Git 2.43.0، build-essential 12.10ubuntu1 |

بررسی محیط ۹ مورد اجباری را موفق و صفر مورد اجباری را ناموفق گزارش کرده است. `protoc` نصب/یافت نشد؛ گزارش می‌گوید قابلیت protobuf tracing در دسترس نیست. این مورد اختیاری است و نباید با موفقیت ساخت gem5 اشتباه گرفته شود.

## ۴. نصب پیش‌نیازها

برای نصب سیستمی روی Ubuntu 24.04، فهرست پیش‌نیازها را با [راهنمای رسمی ساخت gem5](https://www.gem5.org/documentation/general_docs/building) تطبیق دهید. حداقل بسته‌های اصلی برای این پروژه عبارت‌اند از:

```bash
sudo apt update
sudo apt install build-essential git python3-dev zlib1g-dev m4 python3-venv
```

SCons در این محیط داخل محیط مجازی نصب شده است تا به نصب سراسری وابسته نباشد:

```bash
cd /home/abedi/payan-name/gem5
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install SCons==4.11.1
```

اگر دسترسی `sudo` ندارید، log نصب ثبت می‌کند که SCons در `.venv` نصب شده و GNU m4 1.4.19 با دانلود بسته و استخراج محلی آماده شده است. مسیرهای محلی به ابتدای `PATH` افزوده می‌شوند:

```bash
mkdir -p .local/pkgs .local/root
cd .local/pkgs
apt download m4
dpkg-deb -x m4_*.deb ../root
cd ../..
export PATH="$PWD/.local/root/usr/bin:$PWD/.venv/bin:$PATH"
```

نمودار زیر ترتیب بازسازی محیط را نشان می‌دهد. شاخهٔ APT نصب سیستمی را نمایش می‌دهد؛ در محیط ثبت‌شده، SCons و m4 به‌صورت محلی آماده شده‌اند.

```mermaid
flowchart TD
  A[Ubuntu در WSL2] --> B[sudo apt update و نصب بسته‌های اصلی]
  A --> C[python3 -m venv .venv]
  C --> D[فعال‌سازی venv و نصب SCons]
  A --> E[apt download m4 و استخراج با dpkg-deb]
  B --> F[تنظیم PATH ابزارهای محلی]
  D --> F
  E --> F
  F --> G[./scripts/check_environment.sh]
  G --> H[logs/environment_check.log]
```

`protoc` به ساخت اصلی نیاز ندارد؛ آن را فقط اگر به traceهای protobuf نیاز دارید نصب کنید. راهنمای رسمی v26 همچنین پیش‌نیازهای optional دیگری برای قابلیت‌هایی مانند HDF5، Capstone و PNG ذکر می‌کند؛ نبود هرکدام ممکن است آن قابلیت فرعی را غیرفعال کند. گزارش واقعی این محیط و هشدارهای build در فصل ۱۱ آمده‌اند.

## ۵. دریافت سورس gem5

سورس رسمی در `gem5/` قرار دارد. فایل `logs/source_download.log` دریافت checkout را ثبت می‌کند. بررسی Git در این محیط مقدارهای زیر را نشان می‌دهد:

- tag: `v26.0.0.0`
- commit: `fed0e07e930fecf1e73dce94dd44e69a5bf70c46`
- checkout در حالت detached HEAD؛ در زمان بررسی، `git status --short` در مخزن upstream خروجی نداشت.

برای بازسازی checkout در یک پروژهٔ خالی، tag نسخه را صریح انتخاب کنید:

```bash
git clone --branch v26.0.0.0 --depth 1 https://github.com/gem5/gem5.git gem5
git -C gem5 describe --tags --always
```

این راهنما فرض می‌کند که clone محلی از قبل موجود است؛ دستور بالا را روی پوشهٔ موجود اجرا نکنید. tag و commit را همراه هر آزمایش ثبت کنید، چون نام یک نسخهٔ عمومی به‌تنهایی وضعیت تغییرات محلی را مشخص نمی‌کند.

## ۶. کامپایل gem5

اسکریپت پروژه با پیش‌فرض `GEM5_TARGET=RISCV` و `GEM5_JOBS=2` اجرا می‌شود، مسیر SCons و m4 محلی را به `PATH` اضافه می‌کند و خروجی را در `logs/gem5_build.log` ذخیره می‌کند:

```bash
cd /home/abedi/payan-name/gem5
./scripts/build_gem5.sh
```

فرمان پایهٔ معادل از ریشهٔ سورس:

```bash
cd gem5
scons build/RISCV/gem5.opt -j 2
```

`RISCV` هدف ISA است و `opt` نوع باینری بهینه‌شده است. تعداد jobها را می‌توان با متغیر محیطی تنظیم کرد؛ برای نمونه:

```bash
GEM5_TARGET=RISCV GEM5_JOBS=3 ./scripts/build_gem5.sh
```

نمودار ساخت، timeline ثبت‌شده و مقصد log/binary را نشان می‌دهد.

```mermaid
flowchart LR
  A[12:22:25، شروع با 2 job] --> B[وقفه و ادامه با 3 job]
  B --> C[13:34:38، ادامه با 1 job برای کاهش فشار حافظه]
  C --> D[13:47:05، SCons done building targets]
  D --> E[gem5/build/RISCV/gem5.opt]
  E --> F[13:49:55، incremental check up-to-date، exit 0]
  A --> G[logs/gem5_build.log]
```

**نتیجهٔ ساخت: کامل شد.** `logs/gem5_build.log` آغاز ساخت را در `12:22:25 +03:30` با دو job و پایان موفق SCons را در `13:47:05 +03:30` ثبت می‌کند. اجرای نخست در `12:41:53` عمداً متوقف و ادامه با سه job انجام شد. حدود `13:34` مصرف RAM به `7 GiB` و swap به `233 MiB` رسید؛ برای کاهش فشار حافظه، ادامه از `13:34:38` با یک job انجام شد. log همچنین invocation دو-jobی در `13:34:14` را پیش از آن ثبت می‌کند. بازهٔ دیواری از شروع نخست تا پایان نهایی `1 ساعت و 24 دقیقه و 40 ثانیه` است و توقف‌ها/ازسرگیری‌های دستی را نیز شامل می‌شود؛ این عدد زمان خالص کامپایل نیست. باینری اجرایی `gem5/build/RISCV/gem5.opt` با حجم `954 MiB` موجود است. بررسی افزایشی بعدی با `GEM5_JOBS=1 ./scripts/build_gem5.sh` در `13:49:55` آغاز شد؛ SCons در `13:50:04` هدف را up-to-date اعلام کرد و فرمان با کد خروج `0` تمام شد. این بررسی ساخت مجدد محسوب نمی‌شود.

در خروجی نهایی ساخت، SCons هشدار داد که نبود tcmalloc امکان بهبود بالقوهٔ 12٪ در کارایی را از دست می‌دهد؛ همچنین پشتیبانی framebufferهای PNG، HDF5، Capstone و protobuf tracing به‌علت پیش‌نیازهای اختیاری غیرفعال است. این‌ها هشدارهای قابلیت/کارایی‌اند و در این اجرا مانع تولید باینری نشدند.

## ۷. اجرای اولین شبیه‌سازی

پیکربندی [`configs/basic/hello.py`](../configs/basic/hello.py) یک سیستم SE ساده با `SimpleBoard`، یک هستهٔ `TimingSimpleCPU`، حافظهٔ DDR3-1600 و بدون cache می‌سازد. workload پیش‌فرض، باینری RISC-V موجود در `benchmarks/binaries/riscv-hello` است. برای اجرا از ریشهٔ پروژه:

```bash
./scripts/run_hello.sh RISCV
```

فرمان مستقیم متناظر:

```bash
gem5/build/RISCV/gem5.opt \
  --outdir=results/hello-RISCV \
  configs/basic/hello.py --isa riscv
```

جریان اجرا و مقصد خروجی چنین است:

```mermaid
flowchart TD
  A[gem5/build/RISCV/gem5.opt] --> B[./scripts/run_hello.sh RISCV]
  B --> C[configs/basic/hello.py]
  D[benchmarks/binaries/riscv-hello] --> C
  C --> E[SimpleBoard: TimingSimpleCPU و DDR3-1600]
  E --> F[results/hello-RISCV-dvGWNd/]
  F --> G[بررسی config.ini و stats.txt]
```

برای ARM64 باید ابتدا باینری ARM64 ثابت/استاتیک در اختیار باشد و `WORKLOAD_BINARY` را مشخص کنید؛ باینری workload و ساخت gem5 باید با ISA یکسان باشند:

```bash
WORKLOAD_BINARY=/path/to/arm64/hello ./scripts/run_hello.sh ARM
```

**نتیجهٔ hello: اجرا شد.** تلاش نخست در `results/hello-RISCV-d3quDw/` به‌علت guard فایل پیکربندی شبیه‌سازی را آغاز نکرد و فایل stats آن خالی ماند. gem5 نام `__m5_main__` را به اسکریپت می‌دهد؛ guard اصلاح شد تا `__main__` و `__m5_main__` را بپذیرد. اجرای موفق بعدی در `results/hello-RISCV-dvGWNd/` پیام `Hello world!` داد و با `code=0` خارج شد. فرمان ثبت‌شده برای اجرای موفق:

```bash
/home/abedi/payan-name/gem5/gem5/build/RISCV/gem5.opt \
  --outdir=/home/abedi/payan-name/gem5/results/hello-RISCV-dvGWNd \
  /home/abedi/payan-name/gem5/configs/basic/hello.py --isa riscv
```

در `stats.txt` اجرای موفق، `simTicks=517168000`، `simSeconds=0.000517` و `simInsts=6902` ثبت شده‌اند. این آمار به همین hello run تعلق دارند.

## ۸. اولین آزمایش حافظه و Cache

سورس benchmark در [`benchmarks/source/memory_bench.c`](../benchmarks/source/memory_bench.c) است. این برنامه working set را مقداردهی می‌کند، چند بار به‌ترتیب می‌خواند و checksum و مدت‌زمان اندازه‌گیری‌شده توسط خود برنامه را چاپ می‌کند. در دو اجرای ثبت‌شده، یک هستهٔ `TimingSimpleCPU` با فرکانس 1 GHz، L1I برابر 32 KiB، L2 مشترک 256 KiB و DDR3-1600 با address range برابر 256 MiB به کار رفت؛ اندازهٔ L1D به‌ترتیب 16 و 32 KiB بود.

ساخت benchmark استاتیک و اجرای آن:

```bash
./scripts/build_benchmark.sh riscv64
./scripts/run_cache_validation.sh RISCV
```

هر دو اجرای ثبت‌شده working set برابر 2 MiB و سه گذر خواندن داشتند. فرمان‌های دقیق ثبت‌شده در `run.log`:

```bash
/home/abedi/payan-name/gem5/gem5/build/RISCV/gem5.opt \
  --outdir=/home/abedi/payan-name/gem5/results/cache-validation-RISCV-l1d16-sICZCP \
  /home/abedi/payan-name/gem5/configs/basic/cache_validation.py \
  --isa riscv --binary /home/abedi/payan-name/gem5/benchmarks/binaries/riscv64/memory_bench \
  --mib 2 --passes 3 --l1d-size 16KiB

/home/abedi/payan-name/gem5/gem5/build/RISCV/gem5.opt \
  --outdir=/home/abedi/payan-name/gem5/results/cache-validation-RISCV-l1d32-cioSNK \
  /home/abedi/payan-name/gem5/configs/basic/cache_validation.py \
  --isa riscv --binary /home/abedi/payan-name/gem5/benchmarks/binaries/riscv64/memory_bench \
  --mib 2 --passes 3 --l1d-size 32KiB
```

نمودار مسیر داده:

```mermaid
flowchart LR
  A[memory_bench، RISC-V] --> B[TimingSimpleCPU]
  B --> C1[L1I خصوصی، 32 KiB]
  B --> C2[L1D خصوصی، 32 KiB]
  C1 --> D[L2 مشترک، 256 KiB]
  C2 --> D
  D --> E[DDR3-1600، یک کانال، 256 MiB]
  E --> F[stats.txt و config.ini]
```

دو اجرا با `code=0` خاتمه یافتند و checksum برنامه در هر دو `13020460092472557568` بود. شاخص‌های `stats.txt`:

| L1D | دسترسی demand | missهای demand | نرخ miss | چرخهٔ CPU | IPC | simInsts | simSeconds |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 KiB | 1,075,122 | 2,911 | 0.002708 | 6,229,604 | 0.735323 | 4,580,770 | 0.006230 |
| 32 KiB | 1,075,122 | 2,895 | 0.002693 | 6,228,779 | 0.735420 | 4,580,770 | 0.006229 |

برنامه در خروجی خود به‌ترتیب `elapsed_ns=5991393` و `elapsed_ns=5990789` چاپ کرد. دو فرآیند cache در همان ثانیهٔ میزبان (`13:48:44`) آغاز شدند و هم‌زمان اجرا شدند؛ `hostSeconds`های `3.31` و `3.29` هم‌پوشان‌اند و این اجراها benchmark مستقل برای زمان میزبان محسوب نمی‌شوند. اختلاف اعداد جدول، مشاهدهٔ دو اجرای ثبت‌شده است و به‌تنهایی برتری عمومی یک اندازهٔ کش را ثابت نمی‌کند.

در `config.ini` برای L1D و L1I، `StridePrefetcher` با مقدارهای پیش‌فرض (از جمله degree برابر 4) فعال است. شمارنده‌های demand را از شمارنده‌های prefetch جدا بخوانید؛ prefetch می‌تواند بر زمان‌بندی و ترافیک سطوح پایین اثر بگذارد. اجرای کنترل بدون prefetch در این مجموعه ثبت نشده است.

## ۹. فایل‌های خروجی و گزارش‌ها

اجراهای ثبت‌شده در پوشه‌های `results/hello-RISCV-dvGWNd/`، `results/cache-validation-RISCV-l1d16-sICZCP/` و `results/cache-validation-RISCV-l1d32-cioSNK/` قرار دارند. اجرای اولیهٔ hello نیز در `results/hello-RISCV-d3quDw/` ثبت شده، اما `stats.txt` آن خالی است. فایل‌های کلیدی هر اجرای کامل عبارت‌اند از:

| فایل | استفاده |
|---|---|
| `config.ini` | مشاهدهٔ SimObjectهای ساخته‌شده و پارامترهای نهایی، از جمله مقدارهای پیش‌فرض. برای بازبینی اینکه پیکربندی مؤثر با انتظار یکی است مفید است. |
| `config.json` | نسخهٔ JSON اطلاعات پیکربندی. |
| `stats.txt` | آمار ثبت‌شدهٔ شبیه‌سازی، از جمله شمارنده‌های مدل CPU، کش و حافظه‌ای که انتخاب مدل آن‌ها را فراهم کرده باشد. |
| `run.log` | log اجرای پروژه؛ در خروجی‌های ثبت‌شده شامل فرمان، هشدارها، پیام workload و علت/کد خروج است. |
| stdout/stderr جداگانه | اسکریپت‌های پروژه از گزینه‌های پیش‌فرض redirect استفاده نمی‌کنند؛ در اجراهای ثبت‌شده خروجی ترمینال در `run.log` ذخیره شده است. |

`config.ini` را پیش از تفسیر `stats.txt` بخوانید. وجود فایل stats به معنای وجود اندازه‌گیری توان نیست؛ برای توان باید مدل توان صریح و ورودی‌های معتبر تعریف شده باشند. همچنین اعداد host-time مثل `hostSeconds` با زمان شبیه‌سازی یکسان نیستند. برای جزئیات به [راهنمای رسمی آمار gem5](https://www.gem5.org/documentation/learning_gem5/part1/gem5_stats/) و فصل توان در [نقشهٔ منبع](source_map_FA.md) مراجعه کنید.

جریان گزارش‌گیری زیر بر فایل‌های موجود اجرا می‌شود؛ در اجرای دیگری باید مسیر همان خروجی را جایگزین کرد.

```mermaid
flowchart LR
  A[فرمان اجرای پیکربندی] --> B[پوشهٔ results/run-name]
  B --> C[بازبینی config.ini و config.json]
  B --> D[بازبینی stats.txt در صورت وجود]
  E[ثبت tag سورس و فرمان اجرا] --> F[گزارش با ارجاع به فایل‌ها]
  C --> F
  D --> F
  G[logs/environment_check.log و gem5_build.log] --> F
```

پس از اجرای شبیه‌سازی می‌توان فایل‌های مورد انتظار و آمار پایه را با فرمان‌های زیر بازبینی کرد؛ این فرمان‌ها نتیجه‌ای از پیش تعیین نمی‌کنند:

```bash
find results/hello-RISCV-dvGWNd -maxdepth 1 -type f -printf '%f\n'
grep -nE '^\[|^type=|^clk_domain=|^mem_type=|^cpu_type=' \
  results/hello-RISCV-dvGWNd/config.ini
test -s results/hello-RISCV-dvGWNd/stats.txt && \
  grep -nE 'simSeconds|simTicks|simInsts|hostSeconds' \
    results/hello-RISCV-dvGWNd/stats.txt

grep -E 'demandAccesses::total|demandMisses::total|demandMissRate::total|numCycles|\.ipc ' \
  results/cache-validation-RISCV-l1d16-sICZCP/stats.txt
grep -E 'demandAccesses::total|demandMisses::total|demandMissRate::total|numCycles|\.ipc ' \
  results/cache-validation-RISCV-l1d32-cioSNK/stats.txt
```

گزارش‌های خام نصب و build در `logs/` هستند؛ این پوشه، `results/`، `gem5/build/`، `.venv/`، `.local/` و فایل‌های اجرایی benchmark در `.gitignore` آمده‌اند. فایل‌های حجیم و نتایج محلی به‌طور پیش‌فرض به Git اضافه نمی‌شوند.

## ۱۰. آشنایی با سورس‌کد gem5

این پروژه از پیکربندی‌های Python کتابخانهٔ استاندارد v26 استفاده می‌کند. چند مسیر شروع:

| بخش | مسیرهای منبع |
|---|---|
| تعریف CPU و حالت پایه | `gem5/src/cpu/BaseCPU.py` |
| CPU سادهٔ timing و atomic | `gem5/src/cpu/simple/` |
| مدل in-order خط‌لوله‌ای | `gem5/src/cpu/minor/` |
| مدل out-of-order | `gem5/src/cpu/o3/` |
| مدل cache کلاسیک و Ruby | `gem5/src/mem/cache/`، `gem5/src/mem/ruby/` |
| DRAM و کنترلر حافظه | `gem5/src/mem/DRAMInterface.py`، `gem5/src/mem/MemCtrl.py`، `gem5/src/mem/dram_interface.cc` |
| ترکیب سیستم‌های کتابخانهٔ استاندارد | `gem5/src/python/gem5/components/` |
| موتور شبیه‌سازی/رویداد و آمار | `gem5/src/sim/`، `gem5/src/python/m5/stats/` |
| نمونه‌های خود پروژه | `configs/basic/` |

معمولاً برای فهم یک آزمایش، ابتدا پیکربندی Python را دنبال کنید؛ سپس کلاس SimObject و پارامترهایش را پیدا کنید؛ نهایتاً منطق رفتاری C++ و آمار ثبت‌شده را بخوانید. راهنمای جداگانهٔ [نقشهٔ منبع](source_map_FA.md) تفاوت مدل‌های CPU، خروجی‌ها و محدودیت‌های توان را با جزئیات بیشتری شرح می‌دهد.

نمودار زیر ریشهٔ پروژهٔ آزمایشگاه را از checkout upstream جدا می‌کند و مسیرهای اصلی را خلاصه می‌کند:

```mermaid
flowchart TB
  P[ریشهٔ پروژه: /home/abedi/payan-name/gem5]
  P --> S[gem5/ checkout رسمی]
  P --> C[configs/basic/ پیکربندی‌های پروژه]
  P --> B[benchmarks/source/ workloadها]
  P --> R[scripts/ فرمان‌های عملیاتی]
  P --> L[logs/ گزارش‌های خام]
  P --> D[docs/ مستندات پروژه]
  S --> A[src/]
  S --> O[build_opts/ و SConstruct]
  A --> CPU[src/cpu/]
  A --> MEM[src/mem/]
  A --> SIM[src/sim/]
  A --> PY[src/python/gem5/]
  S --> CFG[configs/ نمونه‌های upstream]
```

## ۱۱. مشکلات احتمالی و روش رفع آن‌ها

| نشانه | برداشت از وضعیت فعلی / روش بررسی |
|---|---|
| `scons` یا `m4` در PATH نیست | در این پروژه، مسیر `.venv/bin` و `.local/root/usr/bin` را prepend کنید یا `./scripts/build_gem5.sh` را اجرا کنید؛ خود اسکریپت هر دو مسیر را تنظیم می‌کند. |
| `Python.h` یا `zlib.h` پیدا نمی‌شود | نسخهٔ Python و headerهای توسعه باید با هم سازگار باشند؛ `python3-dev` و `zlib1g-dev` را نصب/بررسی و سپس `scripts/check_environment.sh` را اجرا کنید. |
| هشدار نبودن `protoc` | log فعلی آن را optional و مربوط به protobuf tracing می‌داند؛ نصب لازم است فقط اگر این قابلیت را می‌خواهید. |
| هشدارهای optional حین پیکربندی | log ساخت دربارهٔ نبود tcmalloc، libpng، HDF5، Capstone و protoc پیام دارد. برای نمونه، log می‌گوید نبود libpng پشتیبانی framebufferهای PNG را غیرفعال می‌کند؛ این هشدارها را از خطای قطعی ساخت جدا کنید و قابلیت موردنیاز را بررسی کنید. |
| اجرای اسکریپت می‌گوید `gem5.opt` موجود نیست | در این نصب build در `13:47:05` کامل و binary ایجاد شد. اگر فایل بعداً حذف شد، وضعیت `gem5/build/RISCV/gem5.opt`، `logs/gem5_build.log` و `logs/incremental_build_check.log` را بررسی کنید. |
| workload و باینری gem5 برای ISAهای متفاوت‌اند | `--isa`, build target و executable باید با هم تطبیق داشته باشند؛ hello ARM به باینری `WORKLOAD_BINARY` نیاز دارد. |
| cache validation باینری را پیدا نمی‌کند | مسیر `benchmarks/binaries/riscv64/memory_bench` یا `arm64/memory_bench` را بررسی و با cross compiler هدف بسازید؛ برای RISC-V، در صورت نبود compiler میزبان، اسکریپت `setup_cross_local.sh` در دسترس است. |
| build بسیار کند است | مقدار `GEM5_JOBS` پیش‌فرض پروژه 2 است. با 8 CPU منطقی و RAM ثبت‌شدهٔ 7.5 GiB، تعداد بالاتر را با توجه به حافظهٔ در دسترس انتخاب کنید؛ ظرفیت اسمی CPU تضمین سرعت یا موفقیت build نیست. |
| هشدار ظرفیت DRAM | هر سه شبیه‌سازی کامل هشدار دادند که ظرفیت دستگاه DRAM برابر 8192 MB است ولی address range برابر 256 MiB تنظیم شده است. این عدم تطابق را پیش از نتیجه‌گیری دربارهٔ ظرفیت/توان حافظه اصلاح یا توجیه کنید. |
| هشدار RISC-V profile | run log می‌گوید `RVA23S64` چند extension اجباری را در این build پشتیبانی/گزارش نمی‌کند؛ این هشدار را در ادعای ISA لحاظ کنید. |
| هشدارهای SE و ابزار پیکربندی | run log شامل هشدار pydot برای تولید dot، legacy stat و syscallهای `set_robust_list`/`mprotect` نادیده‌گرفته‌شده است؛ برای workload دیگری، وابستگی آن به syscallها و خروجی موردنیاز را جدا بررسی کنید. |

برای عیب‌یابی از متن خام استفاده کنید و پیام اول خطا را از انتهای فایل استخراج کنید:

```bash
tail -n 100 logs/gem5_build.log
grep -nEi 'error:|fatal|failed|warning|scons:' logs/gem5_build.log | tail -n 80
test -x gem5/build/RISCV/gem5.opt && echo 'RISCV binary is executable'
```

در صورت وجود خطای configure، `gem5/build/RISCV/gem5.build/scons_config.log` را نیز بررسی کنید. فایل‌های تولیدشده در `gem5/build/` را دستی ویرایش نکنید؛ آن‌ها خروجی SCons هستند.

## ۱۲. مسیر پروژه‌های آینده

پس از اجرای دو آزمایش پایه، این گام‌ها می‌توانند پروژه را گسترش دهند:

1. اجرای کنترل‌شده با تغییر یک پارامتر در هر نوبت، برای نمونه اندازهٔ working set یا ظرفیت cache، و نگهداری `config.ini`/`stats.txt` هر اجرا.
2. مقایسهٔ CPUها یا hierarchyهای متفاوت با workload یکسان و نسخه/تنظیمات ثبت‌شده؛ تفاوت مدل را از اختلاف workload جدا نگه دارید.
3. افزودن workloadهای memory-bound یا محاسباتی با binary ثابت برای ISA هدف و ثبت روش ساخت آن.
4. بررسی cache coherence با Ruby و پروتکل مشخص پس از آشنایی با تنظیمات SLICC و مدل‌هایی که در build فعال شده‌اند.
5. افزودن تحلیل انرژی فقط پس از انتخاب مدل توان، اعتبارسنجی پارامترهای سخت‌افزاری، واحدها و پوشش محاسبه؛ چارچوب عمومی gem5 خروجی اندازه‌گیری فیزیکی خودکار تولید نمی‌کند.
6. برای مطالعهٔ دقیق‌تر، تغییر/افزودن SimObject را از نمونه‌های منبع شروع کنید و آزمایش رگرسیون متناسب را تعریف کنید.

### منابع رسمی و محلی

- [راهنمای رسمی ساخت gem5 v26](https://www.gem5.org/documentation/general_docs/building)
- [راهنمای رسمی Getting Started](https://www.gem5.org/getting_started/)
- [نسخهٔ رسمی gem5 v26.0.0.0](https://github.com/gem5/gem5/releases/tag/v26.0.0.0)
- [مستند رسمی پیکربندی ساده](https://www.gem5.org/documentation/learning_gem5/part1/simple_config/)
- [مستند رسمی سیستم حافظه](https://www.gem5.org/documentation/general_docs/memory_system/gem5_memory_system/)
- [مستند رسمی آمار و خروجی](https://www.gem5.org/documentation/learning_gem5/part1/gem5_stats/)
- [مستند رسمی مدل‌سازی توان](https://www.gem5.org/documentation/learning_gem5/part2/arm_power_modelling/)
- [یادداشت انتشار محلی](../gem5/RELEASE-NOTES.md)، [مشخصات محیط](Environment_Specifications.md)، [نقشهٔ منبع فارسی](source_map_FA.md)

برخی صفحات Learning gem5 در سایت رسمی به نسخه‌های قدیمی‌تر مربوط‌اند؛ صفحهٔ مستندات رسمی نیز دربارهٔ این تفاوت هشدار می‌دهد. برای نسخهٔ این پروژه، `gem5/RELEASE-NOTES.md`، تنظیمات و سورس checkout دارای tag `v26.0.0.0` را مرجع نسخه‌ای قرار دهید.
