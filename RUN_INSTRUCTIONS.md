# Application Run Instructions

This document provides instructions for running the Flask application in different environments.

---

### 1. Local Development (Windows)

This setup is recommended for testing and development on your local Windows machine.

1.  **Open Command Prompt (cmd):** Navigate to the project directory where `app.py` is located.

2.  **Install Dependencies:** Run the following command to install or update to the correct Python packages. The `--upgrade` flag ensures that the exact versions specified in the file are installed.
    ```bash
    pip install --upgrade -r requirements.txt
    ```

3.  **Run the Application:** Start the server using this command. The `async_mode='threading'` is configured in the code to be compatible with Windows.
    ```bash
    python app.py
    ```

4.  **Access the Application:** Open your web browser and go to `http://127.0.0.1:5000`. The application should now be running.

---

### 2. Production Deployment (Linux / Baota Panel)

This setup is for deploying the application on a live server.

1.  **Install Dependencies:** Install the correct package versions using the `--upgrade` flag.
    ```bash
    pip install --upgrade -r requirements.txt
    ```

2.  **Run with Gunicorn:** For a production environment, it is highly recommended to use a production-grade server like Gunicorn. Gunicorn is already included in `requirements.txt`.

    Use the following command to start the server. This command will launch the application with 4 worker processes, which is a common practice for handling multiple concurrent users.
    ```bash
    gunicorn --workers 4 --bind 0.0.0.0:5000 "app:socketio"
    ```

    *   **Note:** In Baota Panel, you would typically configure a "Python Project" and enter this command (or a variation of it) into the startup command field.

This approach ensures the application runs efficiently and can handle the demands of a live environment.
