@echo off
echo Activating virtual environment...
call venv\Scripts\activate.bat
echo.
echo Starting Streamlit app...
echo The app will open in your browser at http://localhost:8501
echo Press Ctrl+C to stop the server
echo.
python -m streamlit run streamlit_app.py


