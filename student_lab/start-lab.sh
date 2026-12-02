#!/bin/sh
set -eu
# This same text is the header of the single-file Linux installer.
kit_profile=full
ui_lang=${GEM5_LAB_LANG:-fa}
previous=
for option in "$@"; do
    if [ "$previous" = --lang ]; then ui_lang=$option; fi
    previous=$option
done
say() { if [ "$ui_lang" = en ]; then echo "$2"; else echo "$1"; fi; }
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    if [ "$kit_profile" = connect ]; then
        say 'برای اتصال آزمایشگاه، Python 3.10 یا جدیدتر و gem5 در محیط لینوکس لازم است.' 'Connecting requires Python 3.10 or later and gem5 in Linux.' >&2
        exit 1
    fi
    for option in "$@"; do
        if [ "$option" = "--windows-host" ]; then exit 41; fi
    done
    say 'برای راه‌اندازی، Python 3.10 یا جدیدتر نصب می‌شود.' 'Setup will install Python 3.10 or later.'
    if ! command -v apt-get >/dev/null; then say 'برای نصب خودکار، Ubuntu 24.04 را اجرا کنید.' 'For automatic setup, use Ubuntu 24.04.' >&2; exit 1; fi
    if [ "$(id -u)" = 0 ]; then admin=''; else admin=sudo; fi
    $admin apt-get update
    $admin apt-get install -y python3
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { say 'این توزیع به Python 3.10 یا جدیدتر نیاز دارد. Ubuntu 24.04 پشتیبانی می‌شود.' 'Python 3.10 or later is required. Ubuntu 24.04 is supported.' >&2; exit 1; }
fi
app_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export GEM5_LAB_START_DIR="${GEM5_LAB_START_DIR:-$app_dir}"
if python3 -I -B -c 'import sys,zipfile; sys.exit(not zipfile.is_zipfile(sys.argv[1]))' "$0"; then
    exec python3 -I -B -c 'import sys,zipfile; name="gem5-student-lab/install_release.py"; z=zipfile.ZipFile(sys.argv[1]); code=z.read(name); z.close(); exec(compile(code,name,"exec"))' "$0" "$@"
fi
case "${1-}" in
    serve|run|doctor|template) exec python3 -B "$app_dir/lab.py" "$@" ;;
    *) exec python3 -B "$app_dir/setup_lab.py" "$@" ;;
esac
exit 1

