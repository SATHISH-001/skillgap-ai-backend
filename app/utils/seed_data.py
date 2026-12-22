"""Seed content. DRAFT, NOT EXPERT-REVIEWED: skill targets, weights, questions and resource links must be reviewed
by faculty/industry mentors and links verified before real students rely on them (see README)."""

# name: (category, aliases, prerequisites, topics, practical task)
SKILLS = {
    "Java": ("language", ["core java", "j2ee", "java 8", "java 17"], [], ["Syntax, types and control flow", "OOP: classes, interfaces, inheritance", "Collections and generics", "Exceptions, streams and lambdas"], "Build a console library-management app with collections and exception handling"),
    "Spring Boot": ("framework", ["springboot", "spring framework", "spring mvc"], ["Java"], ["Project setup and auto-configuration", "REST controllers and DTOs", "Dependency injection and beans", "Spring Data JPA and persistence"], "Build a CRUD REST API with Spring Boot and a relational database"),
    "Python": ("language", ["python3", "python 3"], [], ["Syntax, types and control flow", "Functions, modules and packages", "OOP and dataclasses", "Files, exceptions and virtual environments"], "Write a command-line expense tracker that stores data in a file"),
    "FastAPI": ("framework", ["fast api"], ["Python", "REST APIs"], ["Path operations and routing", "Pydantic models and validation", "Dependency injection and auth", "Testing a FastAPI service"], "Build a todo API with authentication and automated tests"),
    "JavaScript": ("language", ["ecmascript", "es6", "vanilla js"], [], ["Variables, types and functions", "Arrays, objects and iteration", "Async: promises and async/await", "DOM and events"], "Build an interactive quiz page without any framework"),
    "TypeScript": ("language", ["ts"], ["JavaScript"], ["Types, interfaces and unions", "Generics and utility types", "Configuring tsconfig", "Typing React and API code"], "Convert a small JavaScript project to strict TypeScript"),
    "React": ("framework", ["reactjs", "react.js", "react native"], ["JavaScript", "HTML/CSS"], ["Components and props", "State and hooks", "Effects and data fetching", "Routing and forms"], "Build a multi-page task manager that fetches data from an API"),
    "HTML/CSS": ("web", ["html", "css", "html5", "css3", "tailwind", "bootstrap"], [], ["Semantic HTML", "Box model and selectors", "Flexbox and grid layout", "Responsive design"], "Recreate a responsive landing page from a design"),
    "SQL": ("database", ["mysql", "postgresql", "postgres", "sqlite", "t-sql", "rdbms"], [], ["SELECT, WHERE and ORDER BY", "Joins", "Aggregation and GROUP BY", "Schema design and indexes"], "Design a normalised schema for a bookstore and write 10 reporting queries"),
    "Git": ("tooling", ["github", "gitlab", "version control"], [], ["Commits, staging and history", "Branching and merging", "Remotes and pull requests", "Resolving conflicts and rebasing"], "Contribute a pull request to a small open-source repository"),
    "Docker": ("devops", ["dockerfile", "docker compose", "containerization", "containerisation", "containers"], ["Linux"], ["Containers vs virtual machines", "Writing a Dockerfile", "Volumes and networking", "Docker Compose"], "Containerize a web API and its database with Docker Compose"),
    "AWS": ("cloud", ["amazon web services", "ec2", "s3", "lambda", "cloudfront"], ["Linux"], ["IAM and account basics", "EC2 and networking (VPC)", "S3 and storage options", "Deploying an app to AWS"], "Deploy a containerised API to AWS and serve static files from S3"),
    "CI/CD": ("devops", ["cicd", "ci cd", "jenkins", "github actions", "gitlab ci", "continuous integration"], ["Git", "Docker"], ["Continuous integration concepts", "Writing a pipeline", "Automated testing in pipelines", "Deployment strategies and secrets"], "Add a build, test and deploy pipeline to an existing repository"),
    "Linux": ("os", ["ubuntu", "bash", "shell scripting", "unix"], [], ["Filesystem and navigation", "Permissions and users", "Processes and services", "Shell scripting basics"], "Write a bash script that backs up a directory and rotates old backups"),
    "REST APIs": ("backend", ["rest api", "restful", "restful api", "restful apis", "web services"], [], ["HTTP methods and status codes", "Resource design and versioning", "Authentication and authorization", "Documentation with OpenAPI"], "Design and document an API for a library system"),
    "Machine Learning": ("ai", ["ml", "scikit-learn", "sklearn", "deep learning", "tensorflow", "pytorch"], ["Python"], ["Supervised learning basics", "Training, validation and test splits", "Evaluation metrics", "Feature engineering and overfitting"], "Train and evaluate a classifier on a public dataset and report precision, recall and F1"),
}

# Additional recognisable skills (resume extraction / self-declaration). They have no curated topics or assessments yet.
_EXTRA = {
    "C": ("language", ["c programming", "c language"]), "C++": ("language", ["cpp", "c plus plus"]),
    "C#": ("language", ["csharp", ".net", "dotnet", "asp.net"]), "Go": ("language", ["golang"]),
    "Kotlin": ("language", []), "Swift": ("language", []), "PHP": ("language", ["laravel"]), "Ruby": ("language", ["ruby on rails"]),
    "Node.js": ("backend", ["nodejs", "express.js", "expressjs"]), "Django": ("framework", []), "Flask": ("framework", []),
    "Angular": ("framework", ["angularjs"]), "Vue.js": ("framework", ["vue", "vuejs"]),
    "MongoDB": ("database", ["mongo", "nosql"]), "Redis": ("database", []), "GraphQL": ("backend", []),
    "Microservices": ("backend", ["micro services", "microservice"]),
    "Kubernetes": ("devops", ["k8s"]), "Terraform": ("devops", ["infrastructure as code"]),
    "Azure": ("cloud", ["microsoft azure"]), "Google Cloud": ("cloud", ["gcp", "google cloud platform"]),
    "Pandas": ("ai", []), "NumPy": ("ai", ["numpy"]), "Natural Language Processing": ("ai", ["nlp", "natural language processing"]),
    "Computer Vision": ("ai", ["opencv", "image processing"]), "Power BI": ("data", ["powerbi"]), "Data Structures": ("fundamentals", ["dsa", "data structures and algorithms", "algorithms"]),
    "Android": ("mobile", ["android development", "android studio"]), "Flutter": ("mobile", ["dart"]),
    "Selenium": ("testing", ["test automation"]), "JUnit": ("testing", ["unit testing", "pytest"]), "Agile": ("practice", ["scrum", "kanban"]),
}
for _n, (_c, _a) in _EXTRA.items():
    SKILLS.setdefault(_n, (_c, _a, [], [], None))

# career: (description, [(skill, required_level, weight)])
CAREERS = {
    "Java Full Stack Developer": ("Builds web applications with a Java back end and a React front end.", [("Java", 90, 25), ("Spring Boot", 80, 25), ("React", 80, 20), ("Docker", 70, 15), ("AWS", 60, 15)]),
    "Python Backend Developer": ("Builds and deploys data-driven APIs and services in Python.", [("Python", 85, 25), ("FastAPI", 75, 20), ("SQL", 75, 20), ("REST APIs", 75, 15), ("Git", 70, 10), ("Docker", 65, 10)]),
    "Frontend Developer": ("Builds accessible, responsive user interfaces for the web.", [("JavaScript", 85, 20), ("React", 85, 25), ("HTML/CSS", 80, 20), ("TypeScript", 75, 15), ("REST APIs", 65, 10), ("Git", 65, 10)]),
    "AI/ML Engineer": ("Develops, evaluates and ships machine-learning models.", [("Machine Learning", 80, 35), ("Python", 85, 25), ("SQL", 60, 10), ("Git", 60, 10), ("Docker", 60, 10), ("Linux", 55, 10)]),
    "DevOps Engineer": ("Automates build, test, deployment and operation of software.", [("Linux", 80, 20), ("Docker", 80, 20), ("CI/CD", 80, 20), ("AWS", 70, 20), ("Git", 75, 10), ("Python", 55, 10)]),
}

RESOURCES = {  # skill: (title, url, difficulty, kind)  -- unverified until an admin checks them
    "Java": ("Dev.java: Learn Java", "https://dev.java/learn/", "beginner", "course"),
    "Spring Boot": ("Spring Guides", "https://spring.io/guides", "beginner", "docs"),
    "Python": ("The Python Tutorial", "https://docs.python.org/3/tutorial/", "beginner", "docs"),
    "FastAPI": ("FastAPI Tutorial", "https://fastapi.tiangolo.com/tutorial/", "beginner", "docs"),
    "JavaScript": ("The Modern JavaScript Tutorial", "https://javascript.info/", "beginner", "course"),
    "TypeScript": ("TypeScript Handbook", "https://www.typescriptlang.org/docs/handbook/intro.html", "intermediate", "docs"),
    "React": ("Learn React", "https://react.dev/learn", "beginner", "docs"),
    "HTML/CSS": ("MDN Learn Web Development", "https://developer.mozilla.org/en-US/docs/Learn_web_development", "beginner", "course"),
    "SQL": ("PostgreSQL Tutorial", "https://www.postgresql.org/docs/current/tutorial.html", "beginner", "docs"),
    "Git": ("Pro Git (book)", "https://git-scm.com/book/en/v2", "beginner", "book"),
    "Docker": ("Docker Get Started", "https://docs.docker.com/get-started/", "beginner", "docs"),
    "AWS": ("AWS Getting Started", "https://aws.amazon.com/getting-started/", "beginner", "docs"),
    "CI/CD": ("GitHub Actions documentation", "https://docs.github.com/en/actions", "intermediate", "docs"),
    "Linux": ("Linux Journey", "https://linuxjourney.com/", "beginner", "course"),
    "REST APIs": ("RESTful API tutorial", "https://restfulapi.net/", "beginner", "docs"),
    "Machine Learning": ("scikit-learn User Guide", "https://scikit-learn.org/stable/user_guide.html", "intermediate", "docs"),
}

# skill: [(prompt, [correct option, wrong, wrong, wrong], topic, difficulty 1-3, explanation)]
# The correct option is written first; the seeder shuffles options and records the index.
QUESTIONS = {
    "Java": [
        ("Which keyword prevents a class from being subclassed?", ["final", "static", "private", "volatile"], "OOP", 1, "A final class cannot be extended."),
        ("What does the JVM execute?", ["Bytecode", "Source code directly", "Javadoc comments", "Only native machine code files"], "JVM", 1, "javac compiles source to bytecode, which the JVM runs."),
        ("Which collection does not allow duplicate elements?", ["HashSet", "ArrayList", "LinkedList", "ArrayDeque"], "Collections", 2, "A Set holds unique elements."),
    ],
    "Spring Boot": [
        ("Which annotation marks the main class and enables auto-configuration?", ["@SpringBootApplication", "@Controller", "@Entity", "@Bean"], "Basics", 1, "It combines configuration, component scanning and auto-configuration."),
        ("Which annotation makes a class a REST controller that returns JSON?", ["@RestController", "@Repository", "@Configuration", "@Service"], "Web", 1, "@RestController = @Controller + @ResponseBody."),
        ("What does @Autowired do?", ["Injects a dependency managed by Spring", "Creates a database table", "Starts the embedded server", "Schedules a task"], "Dependency injection", 2, "Spring supplies the matching bean."),
    ],
    "Python": [
        ("What is len([1, 2, 3][1:])?", ["2", "3", "1", "It raises an error"], "Lists", 1, "The slice [1:] is [2, 3], which has length 2."),
        ("Which built-in type is immutable?", ["tuple", "list", "dict", "set"], "Data types", 1, "Tuples cannot be modified after creation."),
        ("Which keyword makes a function a generator?", ["yield", "return", "lambda", "pass"], "Iterators", 2, "yield produces values lazily."),
    ],
    "FastAPI": [
        ("Which library does FastAPI use for data validation?", ["Pydantic", "Marshmallow", "Cerberus", "Django forms"], "Validation", 1, "Request and response models are Pydantic models."),
        ("Which decorator defines a GET endpoint on `app`?", ["@app.get('/items')", "@app.fetch('/items')", "@get.app('/items')", "@app.route_get('/items')"], "Routing", 1, "FastAPI provides @app.get, @app.post and so on."),
        ("What is Depends used for?", ["Injecting dependencies into path operations", "Pinning package versions", "Defining database tables", "Running background threads"], "Dependency injection", 2, "Depends declares reusable dependencies such as DB sessions or auth."),
    ],
    "JavaScript": [
        ("What does typeof null return?", ["'object'", "'null'", "'undefined'", "'number'"], "Types", 2, "This is a long-standing quirk of the language."),
        ("Which array method returns a new array of transformed elements?", ["map", "forEach", "push", "splice"], "Arrays", 1, "map returns a new array; forEach returns undefined."),
        ("What does === compare?", ["Value and type, without coercion", "Value only, with coercion", "Memory address only", "Type only"], "Operators", 1, "Strict equality does not coerce types."),
    ],
    "TypeScript": [
        ("What must you do before using a value of type unknown?", ["Narrow it with a type check", "Nothing, it is usable directly", "Declare it with let", "Convert it with parseInt"], "Types", 2, "unknown forces narrowing before use."),
        ("Which construct describes an object shape that a class can implement?", ["interface", "enum", "namespace", "declare"], "Types", 1, "A class can `implements` an interface."),
        ("What does `name?: string` mean?", ["The property is optional", "The property is private", "The property is readonly", "The property is always null"], "Types", 1, "The ? marks an optional property."),
    ],
    "React": [
        ("Which hook stores local component state?", ["useState", "useId", "useDebugValue", "useSyncExternalStore"], "Hooks", 1, "useState returns the value and a setter."),
        ("Why does React need a key prop on list items?", ["To identify items between renders", "To style the items", "To make items clickable", "To encrypt item data"], "Rendering", 2, "Keys let React match items across updates."),
        ("When does useEffect with an empty dependency array run?", ["After the first render only", "After every render", "Before every render", "Never"], "Hooks", 2, "An empty array means no dependencies change, so it runs once on mount."),
    ],
    "HTML/CSS": [
        ("Which CSS property adds space between an element's border and its content?", ["padding", "margin", "gap", "outline"], "Box model", 1, "Padding is inside the border; margin is outside."),
        ("Which element is most appropriate for the main navigation links?", ["<nav>", "<div>", "<aside>", "<section>"], "Semantics", 1, "<nav> conveys navigation landmarks to assistive technology."),
        ("Which display value creates a two-dimensional layout of rows and columns?", ["grid", "inline", "flex", "table-cell"], "Layout", 2, "Flexbox is one-dimensional; grid is two-dimensional."),
    ],
    "SQL": [
        ("Which clause filters groups after aggregation?", ["HAVING", "WHERE", "ORDER BY", "LIMIT"], "Aggregation", 2, "WHERE filters rows before grouping; HAVING filters groups."),
        ("Which join returns all rows from the left table, with NULLs where there is no match?", ["LEFT JOIN", "INNER JOIN", "CROSS JOIN", "NATURAL JOIN"], "Joins", 1, "LEFT JOIN keeps unmatched left rows."),
        ("What does a PRIMARY KEY guarantee?", ["Unique, non-null values that identify each row", "Faster text search", "Automatic backups", "Case-insensitive storage"], "Design", 1, "It uniquely identifies rows."),
    ],
    "Git": [
        ("Which command records staged changes as a commit?", ["git commit", "git push", "git fetch", "git stash"], "Basics", 1, "Commit saves the staged snapshot locally."),
        ("What does git merge do?", ["Integrates another branch's history into the current branch", "Deletes the remote branch", "Rewrites every commit hash", "Uploads commits to the server"], "Branching", 1, "Merge combines histories."),
        ("Which command shows uncommitted changes to tracked files?", ["git diff", "git log", "git remote", "git tag"], "Basics", 1, "git diff compares the working tree with the index."),
    ],
    "Docker": [
        ("Which file defines the steps used to build an image?", ["Dockerfile", "package.json", "Makefile", "hosts"], "Images", 1, "A Dockerfile lists build instructions."),
        ("How does a container relate to an image?", ["A container is a running instance of an image", "They are the same thing", "An image is a running process", "A container is a registry"], "Concepts", 1, "Images are templates; containers are instances."),
        ("Which command publishes container port 80 on host port 8080?", ["docker run -p 8080:80 image", "docker run -p 80:8080 image", "docker run --expose 8080 image", "docker run -v 8080:80 image"], "Networking", 2, "-p host:container."),
    ],
    "AWS": [
        ("Which AWS service provides object storage?", ["S3", "EC2", "RDS", "VPC"], "Storage", 1, "S3 stores objects in buckets."),
        ("What does IAM manage?", ["Users, roles and permissions", "Virtual machines", "DNS records", "Billing invoices"], "Security", 1, "Identity and Access Management controls who can do what."),
        ("Which service runs code without provisioning servers?", ["Lambda", "EBS", "Route 53", "Glacier"], "Compute", 2, "Lambda is serverless compute."),
    ],
    "CI/CD": [
        ("What is the main goal of continuous integration?", ["Merge and test changes frequently to catch problems early", "Deploy only once a quarter", "Replace code review", "Avoid automated tests"], "Concepts", 1, "Frequent integration reduces merge risk."),
        ("In a pipeline, what is an artifact?", ["A build output stored for later stages or release", "A failed test", "A branch name", "A server password"], "Pipelines", 2, "Artifacts pass build outputs between stages."),
        ("How should pipeline secrets be handled?", ["Store them in the CI system's secret store", "Commit them to the repository", "Print them in build logs", "Hard-code them in scripts"], "Security", 2, "Secrets belong in a managed secret store."),
    ],
    "Linux": [
        ("Which command lists files in long format with permissions?", ["ls -l", "cd -l", "cat -l", "pwd -l"], "Shell", 1, "ls -l shows permissions, owner and size."),
        ("What does chmod 755 file give the owner?", ["Read, write and execute", "Read only", "Write only", "No access"], "Permissions", 2, "7 = rwx for the owner."),
        ("Which command searches files for a text pattern?", ["grep", "chown", "mkdir", "tar"], "Shell", 1, "grep prints matching lines."),
    ],
    "REST APIs": [
        ("Which HTTP method is idempotent and normally replaces a resource?", ["PUT", "POST", "TRACE", "CONNECT"], "HTTP", 2, "Repeating the same PUT leaves the same state."),
        ("Which status code means a resource was created?", ["201", "204", "301", "404"], "Status codes", 1, "201 Created."),
        ("Which status code means the client is not authenticated?", ["401", "403", "404", "500"], "Status codes", 1, "401 means missing or invalid credentials; 403 means authenticated but not allowed."),
    ],
    "Machine Learning": [
        ("What is overfitting?", ["A model fits training data too closely and generalises poorly", "A model is too simple to learn patterns", "Training data is missing labels", "A model trains too quickly"], "Fundamentals", 1, "It memorises noise instead of learning patterns."),
        ("Why split data into training and test sets?", ["To estimate performance on unseen data", "To double the dataset size", "To remove outliers", "To speed up inference"], "Evaluation", 1, "The test set simulates new data."),
        ("Which metric balances precision and recall?", ["F1 score", "Mean squared error", "R-squared", "Learning rate"], "Evaluation", 2, "F1 is their harmonic mean."),
    ],
}
