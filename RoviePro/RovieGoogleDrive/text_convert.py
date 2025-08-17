import os
import pandas as pd

class ExcelToTextConverter:
    def process_file(self, file_path, output_file):
        """
        Process an Excel file and extract text from all sheets.
        :param file_path: Path to the Excel file.
        :param output_file: File object to write the extracted text.
        """
        try:
            # Load the Excel file
            excel_data = pd.ExcelFile(file_path)

            for sheet_name in excel_data.sheet_names:
                df = excel_data.parse(sheet_name)

                # Create dynamic column-to-description mapping
                column_mapping = {col: f"{col.replace('_', ' ').capitalize()}: {{value}}." for col in df.columns}

                # Write sheet name as a header
                output_file.write(f"\n=== Sheet: {sheet_name} ===\n")

                # Convert each row to text and write to the output file
                for _, row in df.iterrows():
                    text_row = self.row_to_text(row, column_mapping)
                    output_file.write(text_row + '\n')

            print(f"Processed file '{file_path}' and extracted text from all sheets.")
        except Exception as e:
            print(f"Failed to process file '{file_path}': {e}")

    def row_to_text(self, row, column_mapping):
        """
        Convert a single row into a text description.
        :param row: A pandas Series object representing a row.
        :param column_mapping: A dictionary mapping column names to text descriptions.
        :return: A formatted string description of the row.
        """
        text_parts = []
        for column, description in column_mapping.items():
            if column in row and pd.notna(row[column]):
                text_parts.append(description.format(value=row[column]))
        return ' '.join(text_parts)

import pandas as pd

class DoctorScheduleParser:
    def __init__(self, file_path):
        """
        Initialize the parser with the given Excel file.
        :param file_path: Path to the Excel file
        """
        self.file_path = file_path
        self.xl = pd.ExcelFile(self.file_path)
        self.output_lines = []

    def process_sheet(self, sheet_name):
        """
        Process a specific sheet and extract doctor availability information.
        :param sheet_name: Name of the sheet to process
        """
        df = self.xl.parse(sheet_name, header=0)  # Ensure header row is used
        df.columns = df.columns.str.strip()  # Remove extra spaces in column names
        df.iloc[:, 0] = df.iloc[:, 0].fillna(method="ffill")  # Fill missing locations

        # Extract column names
        location_col = df.columns[0]  # First column is "Location"
        day_col = df.columns[1]  # Second column is "Day of Week"
        doctors = df.columns[2:]  # All remaining columns are doctor names

        # Iterate over rows
        for _, row in df.iterrows():
            location = row[location_col]
            day = row[day_col]

            for doctor in doctors:
                if pd.isna(doctor) or not isinstance(doctor, str):
                    continue  # Skip invalid doctor names

                availability = row[doctor]

                if pd.notna(availability) and str(availability).strip():
                    self.output_lines.append(
                        f"Doctor {doctor} is available in {location} ({sheet_name}) on {day} from {availability}."
                    )

    def process_all_sheets(self):
        """
        Process all sheets in the Excel file.
        """
        for sheet in self.xl.sheet_names:
            self.process_sheet(sheet)
