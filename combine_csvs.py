import argparse
import os
import pandas as pd


def combine_csvs(input_dir, output_file):
    """
    Combine all CSV files in the given directory into a single CSV file.

    Parameters:
        input_dir (str): Directory containing the CSV files to combine.
        output_file (str): Path to save the combined CSV file.
    """
    # Get a list of all CSV files in the directory
    csv_files = [f for f in os.listdir(input_dir) if f.endswith(".csv")]

    if not csv_files:
        print("No CSV files found in the specified directory.")
        return

    print(f"Found {len(csv_files)} CSV files. Combining them...")

    # Combine all CSVs
    combined_df = pd.concat(
        [
            pd.read_csv(
                os.path.join(input_dir, f),
            )
            for f in csv_files
        ],
        # ignore_index=True,  # Ignore the index from individual CSV files
    )

    # Save to output file
    if "Unnamed: 0" in combined_df.columns:
        combined_df.drop(columns=["Unnamed: 0"], inplace=True)
    combined_df.to_csv(
        output_file, index=True, index_label="index"
    )  # Include index in the combined CSV
    print(f"Combined CSV saved to: {output_file}")


def main():
    # Create an argument parser
    parser = argparse.ArgumentParser(
        description="Combine all CSV files in a directory into a single CSV.",
        epilog="Example usage: python combine_csvs.py ftp --output_file SRON_combined_20241218.csv",
    )

    # Add arguments
    parser.add_argument(
        "input_dir", type=str, help="Path to the directory containing CSV files to combine."
    )
    parser.add_argument(
        "--output_file",
        type=str,
        default="./combined.csv",
        help="Path to save the combined CSV file (default: ./combined.csv).",
    )

    # Parse arguments
    args = parser.parse_args()

    # Call the combine function
    combine_csvs(args.input_dir, args.output_file)


if __name__ == "__main__":
    main()
