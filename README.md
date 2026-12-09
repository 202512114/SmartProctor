# SmartProctor – AI-Based Online Examination & Proctoring System

SmartProctor is an AI-powered online examination and proctoring platform designed to make online assessments more secure, efficient, and reliable. It provides an integrated environment for conducting examinations, monitoring student activities, automatically evaluating answers, and generating performance reports.

The platform combines modern web technologies with Artificial Intelligence and Computer Vision to improve the online examination experience for both students and administrators.

## 🚀 Features

### 👨‍🎓 Student Module
- Secure student registration and login.
- View available examinations.
- Attempt MCQ, descriptive, and coding assessments.
- Submit examination responses.
- View examination results and performance analytics.

### 👨‍💼 Admin Module
- Secure administrator authentication.
- Create, update, and manage examinations.
- Add, update, and manage questions.
- Manage student information.
- Monitor examination activities.
- View student results and performance reports.

### 🤖 AI-Based Proctoring
- Webcam-based examination monitoring.
- OpenCV-based computer vision integration.
- Detection and monitoring of suspicious examination activities.
- Support for automated examination supervision.

### 📊 Automated Evaluation
- Automatic evaluation of MCQ responses.
- Result generation.
- Student performance tracking.
- Examination analytics.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| React.js | Frontend development |
| Next.js | Frontend framework |
| Python | Backend programming |
| Flask | REST API development |
| MongoDB | Database |
| PyMongo | MongoDB integration |
| OpenCV | Computer vision and proctoring |
| JWT | Authentication |
| Git & GitHub | Version control |

## 🏗️ Project Architecture

```text
SmartProctor/
│
├── frontend/
│   ├── components/
│   ├── pages/
│   ├── public/
│   └── ...
│
├── backend/
│   ├── blueprints/
│   │   ├── login/
│   │   ├── profile/
│   │   ├── exam_management/
│   │   ├── exam_list/
│   │   ├── results/
│   │   ├── proctoring/
│   │   ├── student_dashboard/
│   │   └── admin_dashboard/
│   │
│   ├── app.py
│   ├── config.py
│   └── requirements.txt
│
└── README.md
```

*Note: Update the folder structure above if your actual repository uses different directory names.*

## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/KushalThakkar09/SmartProctor.git
cd SmartProctor
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate the environment.

**Windows:**
```bash
venv\Scripts\activate
```

**Linux / macOS:**
```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the backend directory.

```env
MONGO_URI=mongodb://localhost:27017/smartproctor
SECRET_KEY=your_secret_key
```

Configure other environment variables if required by your implementation.

### 4. Run the Backend

```bash
python app.py
```

### 5. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server using the script configured in your `package.json`:

```bash
npm run dev
```

## 🔐 Authentication

SmartProctor uses JSON Web Tokens (JWT) for authentication.

- Secure login functionality.
- Role-based access for students and administrators.
- Protected application routes.
- Token-based API authentication.

## 🔌 API Overview

The backend provides API modules for:

| Module | Functionality |
|---|---|
| Authentication | Student and admin login |
| Profile | User profile management |
| Exam Management | Create and manage examinations |
| Exam List | Retrieve available examinations |
| Results | Evaluation and result generation |
| Proctoring | Examination activity monitoring |
| Student Dashboard | Student examination overview |
| Admin Dashboard | Administrative overview |

## 🎯 Project Objectives

- Provide a centralized online examination platform.
- Reduce
