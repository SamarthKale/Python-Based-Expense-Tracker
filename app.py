from flask import Flask, render_template, request, redirect, url_for, Response
import json
import os
import uuid
import io
import csv
import base64
from datetime import datetime
import matplotlib.pyplot as plt
import shutil

app = Flask(__name__)

EMOJI_MAP = {
    'Food': '🍔',
    'Travel': '🚗',
    'Groceries': '🛒',
    'Entertainment': '🎬',
    'Utilities': '💡',
    'Health': '❤️',
    'Other': '💰'
}

DATA_FILE = os.path.join('data', 'expenses.json')

def read_expenses():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, 'r') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def write_expenses(expenses):
    if os.path.exists(DATA_FILE):
        shutil.copyfile(DATA_FILE, DATA_FILE + '.bak')
    with open(DATA_FILE, 'w') as f:
        json.dump(expenses, f, indent=4)

@app.route('/')
def index():
    expenses = read_expenses()

    # Filtering
    filter_category = request.args.get('filter_category', '')
    if filter_category:
        expenses = [e for e in expenses if e['category'] == filter_category]

    # Sorting
    sort_by = request.args.get('sort', 'date')
    sort_order = request.args.get('sort_order', 'desc')
    reverse = sort_order == 'desc'
    if sort_by == 'amount':
        expenses.sort(key=lambda e: e['amount'], reverse=reverse)
    else:
        expenses.sort(key=lambda e: e['date'], reverse=reverse)

    total_spent = sum(e['amount'] for e in expenses)
    
    # Get all categories for the filter dropdown
    all_expenses = read_expenses()
    category_totals = {}
    for expense in all_expenses:
        category = expense['category']
        category_totals[category] = category_totals.get(category, 0) + expense['amount']

    return render_template('index.html', 
                           expenses=expenses, 
                           total_spent=total_spent, 
                           category_totals=category_totals, 
                           emoji_map=EMOJI_MAP, 
                           active_page='index', 
                           sort=sort_by, 
                           sort_order=sort_order, 
                           filter_category=filter_category)

@app.route('/add', methods=['GET', 'POST'])
def add_expense_route():
    if request.method == 'POST':
        expenses = read_expenses()
        new_expense = {
            'id': str(uuid.uuid4()),
            'date': request.form['date'],
            'category': request.form['category'],
            'amount': float(request.form['amount']),
            'note': request.form['note']
        }
        expenses.append(new_expense)
        write_expenses(expenses)
        return redirect(url_for('index'))
    return render_template('add_expense.html', active_page='add_expense_route')

@app.route('/delete/<id>')
def delete_expense(id):
    expenses = read_expenses()
    expenses = [e for e in expenses if e['id'] != id]
    write_expenses(expenses)
    return redirect(url_for('index'))

@app.route('/edit/<id>', methods=['GET', 'POST'])
def edit_expense(id):
    expenses = read_expenses()
    expense = next((e for e in expenses if e['id'] == id), None)
    if not expense:
        return redirect(url_for('index'))

    if request.method == 'POST':
        expense['date'] = request.form['date']
        expense['category'] = request.form['category']
        expense['amount'] = float(request.form['amount'])
        expense['note'] = request.form['note']
        write_expenses(expenses)
        return redirect(url_for('index'))

    return render_template('edit_expense.html', expense=expense, active_page='edit_expense')

@app.route('/export/<format>')
def export_data(format):
    expenses = read_expenses()
    if format == 'json':
        return Response(
            json.dumps(expenses, indent=4),
            mimetype='application/json',
            headers={'Content-Disposition': 'attachment;filename=expenses.json'}
        )
    elif format == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['id', 'date', 'category', 'amount', 'note'])
        for expense in expenses:
            writer.writerow([expense['id'], expense['date'], expense['category'], expense['amount'], expense['note']])
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment;filename=expenses.csv'}
        )
    return redirect(url_for('index'))

@app.route('/summary')
def summary():
    expenses = read_expenses()

    # --- Generate Pie Chart ---
    category_totals = {}
    for expense in expenses:
        category = expense['category']
        category_totals[category] = category_totals.get(category, 0) + expense['amount']
    
    plt.figure(figsize=(8, 6))
    plt.pie(category_totals.values(), labels=category_totals.keys(), autopct='%1.1f%%', startangle=140)
    plt.title('Expense Distribution by Category')
    plt.axis('equal')
    
    img = io.BytesIO()
    plt.savefig(img, format='png', bbox_inches='tight')
    img.seek(0)
    pie_chart = base64.b64encode(img.getvalue()).decode('utf8')
    plt.close()

    # --- Generate Bar Chart ---
    monthly_totals = {}
    for expense in expenses:
        month = datetime.strptime(expense['date'], '%Y-%m-%d').strftime('%Y-%m')
        monthly_totals[month] = monthly_totals.get(month, 0) + expense['amount']

    sorted_months = sorted(monthly_totals.keys())
    sorted_totals = [monthly_totals[m] for m in sorted_months]

    plt.figure(figsize=(10, 6))
    plt.bar(sorted_months, sorted_totals, color='#4A90E2')
    plt.xlabel('Month')
    plt.ylabel('Total Spent (₹)')
    plt.title('Monthly Spending Overview')
    plt.xticks(rotation=45)
    plt.tight_layout()

    img = io.BytesIO()
    plt.savefig(img, format='png', bbox_inches='tight')
    img.seek(0)
    bar_chart = base64.b64encode(img.getvalue()).decode('utf8')
    plt.close()

    # --- Generate Line Chart ---
    expenses_sorted_by_date = sorted(expenses, key=lambda e: e['date'])
    dates = [e['date'] for e in expenses_sorted_by_date]
    amounts = [e['amount'] for e in expenses_sorted_by_date]

    plt.figure(figsize=(10, 6))
    plt.plot(dates, amounts, marker='o', linestyle='-', color='#50E3C2')
    plt.xlabel('Date')
    plt.ylabel('Amount Spent (₹)')
    plt.title('Spending Trend Over Time')
    plt.xticks(rotation=45)
    plt.tight_layout()

    img = io.BytesIO()
    plt.savefig(img, format='png', bbox_inches='tight')
    img.seek(0)
    line_chart = base64.b64encode(img.getvalue()).decode('utf8')
    plt.close()

    return render_template('summary.html', active_page='summary', pie_chart=pie_chart, bar_chart=bar_chart, line_chart=line_chart)

if __name__ == '__main__':
    if not os.path.exists('data'):
        os.makedirs('data')
    app.run(debug=True)
