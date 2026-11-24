from .connect_to_gdrive import get_client, spreadsheet_name


class StudentDataSingleton:
    """Cache the {student_id: student_name} roster for each section."""

    _cache = {}

    @classmethod
    def get_student_list(cls, section):
        section = int(section)
        if section in cls._cache:
            return cls._cache[section]

        print(f"--- Fetching data for Section {section} from Google Sheets ---")
        sheet = get_client().open(spreadsheet_name()).get_worksheet(section - 1)
        if sheet is None:
            raise ValueError(f"Section {section} does not exist in the roster spreadsheet.")

        records = sheet.get_all_records()
        roster = {
            str(item["student_id"]).strip(): str(item["student_name"]).strip()
            for item in records
            if "student_id" in item and "student_name" in item
        }
        cls._cache[section] = roster
        return roster

    @classmethod
    def get_all_student_ids(cls, section):
        return list(cls.get_student_list(section=section).keys())

    @classmethod
    def find_student_from_id(cls, section, student_id):
        roster = cls.get_student_list(section=section)
        if student_id not in roster:
            raise KeyError(f"No student with ID {student_id} in section {section}.")
        return roster[student_id]
