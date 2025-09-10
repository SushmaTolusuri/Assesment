import os
import time
import pandas as pd
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from .models import Dataset

def index(request):
    """Landing page with hero section, upload form, and benefit cards."""
    return render(request, 'cleaner/index.html')

def upload_dataset(request):
    """AJAX endpoint to handle file upload with progress reporting and save dataset to the database."""
    if request.method == 'POST':
        start_time = time.time()
        uploaded_file = request.FILES.get('dataset')
        if not uploaded_file:
            return JsonResponse({'error': 'No file selected. Please choose a file to upload.'}, status=400)
        
        filename = uploaded_file.name
        ext = os.path.splitext(filename)[1].lower()
        if ext not in ['.csv', '.json', '.xlsx']:
            return JsonResponse({'error': 'Unsupported file format. Accepted formats: CSV, JSON, XLSX.'}, status=400)
        
        try:
            # Read file using Pandas based on its extension
            if ext == '.csv':
                df = pd.read_csv(uploaded_file)
            elif ext == '.xlsx':
                df = pd.read_excel(uploaded_file)
            elif ext == '.json':
                df = pd.read_json(uploaded_file)
            
            # Convert DataFrame to JSON (using 'split' orientation)
            json_data = df.to_json(orient='split')
            
            # Create and save a Dataset instance
            dataset = Dataset.objects.create(
                name=filename,
                file=uploaded_file,
                data=json_data,
                file_type=ext
            )
            # Save the dataset id in the session for further processing
            request.session['dataset_id'] = dataset.id
            upload_time = time.time() - start_time
            return JsonResponse({
                'message': 'File uploaded successfully',
                'upload_time': upload_time
            })
        except Exception as e:
            return JsonResponse({'error': f'Error processing file: {str(e)}'}, status=500)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)

def overview(request):
    """
    Overview page that displays:
      - Total number of records and columns in colored cards
      - Time taken to generate the overview
      - A preview of the first 10 records
      - Buttons to proceed to Missing Values analysis and to go back home
    """
    start_time = time.time()
    dataset_id = request.session.get('dataset_id')
    if not dataset_id:
        return redirect('cleaner:index')
    
    try:
        dataset = Dataset.objects.get(pk=dataset_id)
    except Dataset.DoesNotExist:
        return redirect('cleaner:index')
    
    df = pd.read_json(dataset.data, orient='split')
    total_records = df.shape[0]
    total_columns = df.shape[1]
    preview = df.head(10).to_html(classes="table table-striped", index=False)
    overview_time = round(time.time() - start_time, 2)
    
    context = {
        'total_records': total_records,
        'total_columns': total_columns,
        'overview_time': overview_time,
        'preview': preview,
    }
    return render(request, 'cleaner/overview.html', context)

import os
import time
import pandas as pd
from django.shortcuts import render, redirect
from .models import Dataset

def check_missing(request):
    """
    Missing values view:
      - Displays a table with missing count and percentage for each column.
      - Provides a form to select one or more columns and an action:
            • Drop Column
            • Impute with Mean
            • Impute with Median
            • Drop Rows with Missing Values
      - Times each action and accumulates the total missing-values handling time.
    """
    dataset_id = request.session.get('dataset_id')
    if not dataset_id:
        return redirect('cleaner:index')
    
    try:
        dataset = Dataset.objects.get(pk=dataset_id)
    except Dataset.DoesNotExist:
        return redirect('cleaner:index')
    
    df = pd.read_json(dataset.data, orient='split')
    
    # Calculate missing info for each column
    missing_info = []
    for col in df.columns:
        missing_count = df[col].isnull().sum()
        missing_percent = round((missing_count / len(df)) * 100, 2)
        missing_info.append({
            'column': col,
            'missing_count': missing_count,
            'missing_percent': missing_percent,
        })
    
    # Initialize total missing time in session if not set
    if 'missing_time' not in request.session:
        request.session['missing_time'] = 0.0
    
    message = None
    error = None
    
    if request.method == 'POST':
        # Use getlist() to retrieve multiple selected columns
        selected_columns = request.POST.getlist('columns')
        action = request.POST.get('action')
        if not selected_columns:
            error = "Please select at least one column."
            return render(request, 'cleaner/missing_values.html', {
                'missing_info': missing_info,
                'error': error,
                'total_missing_time': request.session['missing_time']
            })
        
        start_action = time.time()
        for col in selected_columns:
            if col not in df.columns:
                error = f"Column {col} does not exist."
                return render(request, 'cleaner/missing_values.html', {
                    'missing_info': missing_info,
                    'error': error,
                    'total_missing_time': request.session['missing_time']
                })
            if action == 'drop_column':
                df = df.drop(columns=[col])
            elif action == 'impute_mean':
                if pd.api.types.is_numeric_dtype(df[col]):
                    df[col] = df[col].fillna(df[col].mean())
                else:
                    error = f"Column {col} is not numeric; cannot impute with mean."
                    return render(request, 'cleaner/missing_values.html', {
                        'missing_info': missing_info,
                        'error': error,
                        'total_missing_time': request.session['missing_time']
                    })
            elif action == 'impute_median':
                if pd.api.types.is_numeric_dtype(df[col]):
                    df[col] = df[col].fillna(df[col].median())
                else:
                    error = f"Column {col} is not numeric; cannot impute with median."
                    return render(request, 'cleaner/missing_values.html', {
                        'missing_info': missing_info,
                        'error': error,
                        'total_missing_time': request.session['missing_time']
                    })
            elif action == 'drop_rows':
                df = df[df[col].notnull()]
            else:
                error = "Invalid action selected."
                return render(request, 'cleaner/missing_values.html', {
                    'missing_info': missing_info,
                    'error': error,
                    'total_missing_time': request.session['missing_time']
                })
        end_action = time.time()
        action_time = round(end_action - start_action, 2)
        total_missing_time = request.session.get('missing_time', 0.0) + action_time
        request.session['missing_time'] = total_missing_time
        
        # Update the dataset record in the database
        dataset.data = df.to_json(orient='split')
        dataset.save()
        
        # Recalculate missing info after the cleaning action
        missing_info = []
        for col in df.columns:
            missing_count = df[col].isnull().sum()
            missing_percent = round((missing_count / len(df)) * 100, 2)
            missing_info.append({
                'column': col,
                'missing_count': missing_count,
                'missing_percent': missing_percent,
            })
        message = f"Action '{action}' applied on columns: {', '.join(selected_columns)} in {action_time} seconds."
        return render(request, 'cleaner/missing_values.html', {
            'missing_info': missing_info,
            'message': message,
            'total_missing_time': total_missing_time
        })
    
    return render(request, 'cleaner/missing_values.html', {
        'missing_info': missing_info,
        'total_missing_time': request.session.get('missing_time', 0.0)
    })


def duplicates(request):
    """
    Duplicates view:
      - Calculates and displays duplicate records.
      - Shows a card with the time taken to calculate duplicates.
      - Provides a button to remove duplicates, timing that action.
    """
    dataset_id = request.session.get('dataset_id')
    if not dataset_id:
        return redirect('cleaner:index')
    try:
        dataset = Dataset.objects.get(pk=dataset_id)
    except Dataset.DoesNotExist:
        return redirect('cleaner:index')
    
    start_calc = time.time()
    df = pd.read_json(dataset.data, orient='split')
    duplicate_df = df[df.duplicated(keep=False)]
    calc_time = round(time.time() - start_calc, 2)
    
    if 'duplicates_time' not in request.session:
        request.session['duplicates_time'] = 0.0
    
    removal_message = None
    if request.method == 'POST' and 'remove_duplicates' in request.POST:
        start_action = time.time()
        df = df.drop_duplicates(keep='first')
        dataset.data = df.to_json(orient='split')
        dataset.save()
        action_time = round(time.time() - start_action, 2)
        total_duplicates_time = request.session.get('duplicates_time', 0.0) + action_time
        request.session['duplicates_time'] = total_duplicates_time
        duplicate_df = df[df.duplicated(keep=False)]
        removal_message = f"Duplicates removed in {action_time} seconds."
    
    context = {
        'duplicate_table': duplicate_df.to_html(classes="table table-striped", index=False),
        'calc_time': calc_time,
        'duplicates_time': request.session.get('duplicates_time', 0.0),
        'removal_message': removal_message,
    }
    return render(request, 'cleaner/duplicates.html', context)

import os
import time
import pandas as pd
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from .models import Dataset

def outliers(request):
    """
    Outliers view:
      - Calculates outliers for numeric columns using the IQR method.
      - Displays a card showing the calculation time.
      - Allows the user to select one or more columns via a multi-select dropdown.
      - Lets the user choose an action (drop outliers or replace with mean) to apply to all selected columns.
      - Times each action and accumulates the total outlier handling time.
      - Computes for each numeric column the count and percentage of outliers.
    """
    from .models import Dataset  # Ensure Dataset is imported

    dataset_id = request.session.get('dataset_id')
    if not dataset_id:
        return redirect('cleaner:index')
    try:
        dataset = Dataset.objects.get(pk=dataset_id)
    except Dataset.DoesNotExist:
        return redirect('cleaner:index')
    
    # Load dataset as DataFrame and get numeric columns
    df = pd.read_json(dataset.data, orient='split')
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()

    # Helper function: Calculate outliers info (count and percentage) for a given column.
    def calc_outliers_info(df, col):
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        mask = (df[col] < lower_bound) | (df[col] > upper_bound)
        count = int(df[col][mask].count())
        total = len(df)
        percentage = round((count / total) * 100, 2) if total > 0 else 0
        return count, percentage

    # Precompute outliers info for all numeric columns into a list of dictionaries.
    start_calc = time.time()
    outliers_info_list = []
    for col in numeric_cols:
        count, percentage = calc_outliers_info(df, col)
        outliers_info_list.append({
            'col': col,
            'count': count,
            'percentage': percentage,
        })
    calc_time = round(time.time() - start_calc, 2)
    
    # Initialize total outlier handling time in session if not set.
    if 'outliers_time' not in request.session:
        request.session['outliers_time'] = 0.0

    message = None
    error = None

    if request.method == 'POST':
        # Get a list of selected columns (multi-select)
        selected_columns = request.POST.getlist('columns')
        action = request.POST.get('action')
        if not selected_columns:
            error = "Please select at least one column."
        else:
            start_action = time.time()
            # Process each selected column.
            for col in selected_columns:
                if col not in numeric_cols:
                    error = f"Invalid column selected: {col}."
                    break
                if action == 'drop_outliers':
                    Q1 = df[col].quantile(0.25)
                    Q3 = df[col].quantile(0.75)
                    IQR = Q3 - Q1
                    lower_bound = Q1 - 1.5 * IQR
                    upper_bound = Q3 + 1.5 * IQR
                    df = df[(df[col] >= lower_bound) & (df[col] <= upper_bound)]
                elif action == 'replace_with_mean':
                    if pd.api.types.is_numeric_dtype(df[col]):
                        Q1 = df[col].quantile(0.25)
                        Q3 = df[col].quantile(0.75)
                        IQR = Q3 - Q1
                        lower_bound = Q1 - 1.5 * IQR
                        upper_bound = Q3 + 1.5 * IQR
                        mask = (df[col] < lower_bound) | (df[col] > upper_bound)
                        mean_val = df[col].mean()
                        df.loc[mask, col] = mean_val
                    else:
                        error = f"Column {col} is not numeric; cannot replace outliers."
                        break
                else:
                    error = "Invalid action selected."
                    break
            end_action = time.time()
            action_time = round(end_action - start_action, 2)
            total_outliers_time = request.session.get('outliers_time', 0.0) + action_time
            request.session['outliers_time'] = total_outliers_time

            if not error:
                message = f"Action '{action}' applied on columns: {', '.join(selected_columns)} in {action_time} seconds."
                # Update dataset in the database.
                dataset.data = df.to_json(orient='split')
                dataset.save()
                # Recalculate outliers info for all numeric columns.
                outliers_info_list = []
                for col in numeric_cols:
                    count, percentage = calc_outliers_info(df, col)
                    outliers_info_list.append({
                        'col': col,
                        'count': count,
                        'percentage': percentage,
                    })

    context = {
        'numeric_cols': numeric_cols,
        'outliers_info_list': outliers_info_list,
        'calc_time': calc_time,
        'outliers_time': request.session.get('outliers_time', 0.0),
        'message': message,
        'error': error,
    }
    return render(request, 'cleaner/outliers.html', context)

import time
import pandas as pd
from django.shortcuts import render, redirect
from django.http import HttpResponse
from .models import Dataset

def cleaned_overview(request):
    """
    Cleaned Dataset Overview:
      - Displays three summary tables: missing values, duplicates, and outliers.
      - Shows the final cleaned dataset.
      - Displays cards for:
          • Missing Values Handling Time
          • Duplicates Handling Time
          • Outliers Handling Time
          • Overview Execution Time (time to generate this view)
          • Total Cleaning Time (sum of the three cleaning steps)
      - Provides navigation buttons for downloading the cleaned dataset or going back to cleaning.
    """
    start_overview = time.time()
    
    dataset_id = request.session.get('dataset_id')
    if not dataset_id:
        return redirect('cleaner:index')
    try:
        dataset = Dataset.objects.get(pk=dataset_id)
    except Dataset.DoesNotExist:
        return redirect('cleaner:index')
    
    # Load the cleaned dataset
    df = pd.read_json(dataset.data, orient='split')
    
    # Missing Values Summary
    missing_summary = []
    for col in df.columns:
        missing_count = df[col].isnull().sum()
        missing_percentage = round((missing_count / len(df)) * 100, 2) if len(df) > 0 else 0
        missing_summary.append({
            'Column': col,
            'Missing Count': missing_count,
            'Missing Percentage (%)': missing_percentage,
        })
    missing_df = pd.DataFrame(missing_summary)
    missing_table = missing_df.to_html(classes="table table-striped", index=False)
    
    # Duplicates Summary
    duplicates_df = df[df.duplicated(keep=False)]
    if duplicates_df.empty:
        duplicates_table = "<p>No duplicate records found.</p>"
    else:
        duplicates_table = duplicates_df.to_html(classes="table table-striped", index=False)
    
    # Outliers Summary for Numeric Columns using IQR Method
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    outliers_summary = []
    for col in numeric_cols:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        mask = (df[col] < lower_bound) | (df[col] > upper_bound)
        count = int(df[col][mask].count())
        percentage = round((count / len(df)) * 100, 2) if len(df) > 0 else 0
        outliers_summary.append({
            'Column': col,
            'Outlier Count': count,
            'Outlier Percentage (%)': percentage,
            'Technique': 'IQR Method'
        })
    outliers_df = pd.DataFrame(outliers_summary)
    outliers_table = outliers_df.to_html(classes="table table-striped", index=False)
    
    # Final cleaned dataset table (if needed)
    cleaned_table = df.to_html(classes="table table-striped", index=False)
    
    # Execution times
    overview_execution_time = round(time.time() - start_overview, 2)
    missing_time = request.session.get('missing_time', 0.0)
    duplicates_time = request.session.get('duplicates_time', 0.0)
    outliers_time = request.session.get('outliers_time', 0.0)
    total_cleaning_time = round(missing_time + duplicates_time + outliers_time, 2)
    
    context = {
        'missing_table': missing_table,
        'duplicates_table': duplicates_table,
        'outliers_table': outliers_table,
        'cleaned_table': cleaned_table,
        'overview_execution_time': overview_execution_time,
        'missing_time': missing_time,
        'duplicates_time': duplicates_time,
        'outliers_time': outliers_time,
        'total_cleaning_time': total_cleaning_time,
    }
    return render(request, 'cleaner/cleaned_overview.html', context)

def download_cleaned(request):
    """
    Download the final cleaned dataset as a CSV file.
    """
    dataset_id = request.session.get('dataset_id')
    if not dataset_id:
        return redirect('cleaner:index')
    try:
        dataset = Dataset.objects.get(pk=dataset_id)
    except Dataset.DoesNotExist:
        return redirect('cleaner:index')
    df = pd.read_json(dataset.data, orient='split')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="cleaned_dataset.csv"'
    df.to_csv(response, index=False)
    return response

