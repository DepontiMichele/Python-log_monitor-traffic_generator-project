readme_content = """# Nginx Log Analytics Suite

This project is a complete toolset for simulating, cleaning, and analyzing Nginx server logs. It demonstrates how to handle a data pipeline from raw text files to professional reports.

## 📁 What's inside?

The repository includes scripts to manage the entire lifecycle of a log file:

* **`nginx-setup_env.sh`**: Automatically installs Nginx and configures special test paths (500, 502, 503).
* **`traffic_generator.py`**: Simulates real users visiting your site to create traffic in the log.
* **`log_normalizer.py`**: Takes the messy raw Nginx logs and turns them into a clean, easy-to-read format.
* **`log_monitor.py`**: An interactive dashboard to filter logs, count errors, and save reports.
* **`nginx-rollback_env.sh`**: Cleans up everything and returns your system to its original state.

## 🚀 How to use it

Follow these steps in order to see the project in action:

1.  **Setup the environment**:
    ```bash
    bash nginx-setup_env.sh
    ```
    *(Note: You might need to log out and back in after this step to update permissions)*

2.  **Generate some traffic**:
    ```bash
    python traffic_generator.py
    ```

3.  **Clean the logs**:
    ```bash
    python log_normalizer.py
    ```

4.  **Analyze the data**:
    ```bash
    python log_monitor.py
    ```

## 📊 Why this project?

This suite simulates a real-world **DevOps** workflow. It teaches how to:
* Automate system configurations using Bash.
* Parse complex strings using Python.
* Transform raw data into structured dictionaries.
* Create interactive CLI tools for system monitoring.

---

### 💡 Pro Tip
When you are done with the exercise, you can remove Nginx and all configurations by running:
```bash
bash nginx-rollback_env.sh --remove-nginx
