"""Model validation and diagrams for the browser sandbox."""
import json

from architecture import default_field, scene
from catalog import FIELDS, LESSONS, expand, value_label
from i18n import set_language, tr
from processors import normalize, profile_id, verify


def handle(action, payload, profiles, classes, locale):
    set_language(locale)
    data = json.loads(payload)
    library = json.loads(profiles)
    try:
        if action in ("processor-check", "processors"):
            profile = normalize(data)
            verify(profile, json.loads(classes))
            value = profile if action == "processor-check" else {
                "id": profile_id(profile), "processor": profile,
            }
        else:
            experiment, cases = expand(data["experiment"] if action == "architecture" else data, library)
            if action == "validate":
                value = {"experiment": experiment, "count": len(cases)}
            elif action == "architecture":
                lesson = experiment["lesson"]
                field = data.get("field") or default_field(experiment)
                index = data.get("case", 1)
                if field not in LESSONS[lesson]["fields"] or type(index) is not int or not 1 <= index <= len(cases):
                    raise ValueError(tr("بخش یا حالت انتخاب‌شده معتبر نیست."))
                labels = [
                    " · ".join(FIELDS[key]["label"] + " " + str(
                        row["processor_name"] if key == "cpu" and "processor_name" in row
                        else value_label(key, row[key])
                    ) for key in experiment["sweep"])
                    for row in cases
                ]
                value = {"scene": scene(lesson, cases[index - 1], field), "cases": labels, "case": index}
            else:
                raise ValueError("Unsupported sandbox operation")
    except ValueError as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
    return json.dumps({"value": value}, ensure_ascii=False, allow_nan=False)
