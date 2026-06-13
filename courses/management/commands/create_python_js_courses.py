"""
Management command to create Python and JavaScript courses with comprehensive lessons.
Run with: python manage.py create_python_js_courses
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from courses.models import Course, Lesson, CourseCategory, CourseBadge
from django.utils.text import slugify

User = get_user_model()


class Command(BaseCommand):
    help = 'Creates Python and JavaScript courses with comprehensive lessons'

    def handle(self, *args, **options):
        # Get or create an admin/instructor user
        admin_user = User.objects.filter(role__in=['admin', 'instructor']).first()
        
        if not admin_user:
            self.stdout.write(self.style.ERROR('No admin or instructor user found. Please create one first.'))
            return
        
        # Get or create categories
        python_category, _ = CourseCategory.objects.get_or_create(name='Python')
        js_category, _ = CourseCategory.objects.get_or_create(name='JavaScript')
        
        # Python Course
        python_course, created = Course.objects.get_or_create(
            title='Python Programming',
            defaults={
                'description': '''Master Python programming from the ground up! This comprehensive course covers everything from basic syntax to advanced concepts like object-oriented programming, file handling, and working with libraries. Perfect for beginners who want to learn one of the most popular programming languages in the world.

Python is used in web development, data science, artificial intelligence, automation, and much more. By the end of this course, you'll be able to write Python programs, work with data structures, handle files, and build real-world applications.''',
                'instructor': admin_user,
                'category': python_category,
                'language': 'en',
                'status': 'Active',
                'level': 'beginner',
                'duration': '4_weeks',
                'learning_points': 'Learn Python syntax and fundamentals; Master variables, data types, and operators; Understand control structures (if/else, loops); Work with functions and modules; Explore data structures (lists, dictionaries, tuples); Learn object-oriented programming; Handle files and exceptions; Work with popular Python libraries'
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created Python course: {python_course.title}'))
        else:
            self.stdout.write(self.style.WARNING(f'Python course already exists: {python_course.title}'))
        
        # JavaScript Course
        js_course, created = Course.objects.get_or_create(
            title='JavaScript Programming',
            defaults={
                'description': '''Learn JavaScript, the language that powers the web! This course will take you from JavaScript basics to advanced concepts including DOM manipulation, asynchronous programming, and modern ES6+ features.

JavaScript is essential for web development and is used in frontend frameworks like React, Vue, and Angular, as well as backend with Node.js. You'll learn to create interactive websites, handle user events, work with APIs, and build dynamic web applications.''',
                'instructor': admin_user,
                'category': js_category,
                'language': 'en',
                'status': 'Active',
                'level': 'beginner',
                'duration': '4_weeks',
                'learning_points': 'Master JavaScript fundamentals; Understand variables, data types, and operators; Learn control flow and loops; Work with functions and scope; Manipulate the DOM; Handle events and user interactions; Understand asynchronous JavaScript (Promises, async/await); Learn ES6+ modern features; Work with APIs and JSON'
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created JavaScript course: {js_course.title}'))
        else:
            self.stdout.write(self.style.WARNING(f'JavaScript course already exists: {js_course.title}'))
        
        # Python Lessons
        python_lessons = [
            {
                'title': 'Introduction to Python',
                'introduction': 'Welcome to Python! Learn what Python is, why it\'s popular, and how to set up your development environment.',
                'content': '''<h2>What is Python?</h2>
<p>Python is a high-level, interpreted programming language known for its simplicity and readability. Created by Guido van Rossum and first released in 1991, Python has become one of the most popular programming languages in the world.</p>

<h3>Why Learn Python?</h3>
<ul>
<li><strong>Easy to Learn:</strong> Python has a simple syntax that is easy to read and write</li>
<li><strong>Versatile:</strong> Used in web development, data science, AI, automation, and more</li>
<li><strong>Large Community:</strong> Extensive libraries and frameworks available</li>
<li><strong>High Demand:</strong> Python developers are in high demand in the job market</li>
</ul>

<h3>Setting Up Python</h3>
<p>To get started with Python, you need to:</p>
<ol>
<li>Download Python from python.org</li>
<li>Install Python on your computer</li>
<li>Choose a code editor (VS Code, PyCharm, or IDLE)</li>
</ol>

<h3>Your First Python Program</h3>
<pre><code>print("Hello, World!")
</code></pre>
<p>This simple program prints "Hello, World!" to the screen. The <code>print()</code> function is used to display output.</p>''',
                'duration': '30_min'
            },
            {
                'title': 'Variables and Data Types',
                'introduction': 'Learn about variables and the different data types in Python including strings, numbers, and booleans.',
                'content': '''<h2>Variables in Python</h2>
<p>Variables are containers for storing data values. In Python, you don't need to declare the type of a variable - Python automatically determines it.</p>

<pre><code># Creating variables
# Variables store data that can be used later in your program

name = "John"        # String variable - stores text
age = 25            # Integer variable - stores whole numbers
height = 5.9        # Float variable - stores decimal numbers
is_student = True    # Boolean variable - stores True or False

# You can use these variables later
print(name)         # Prints: John
print(age)          # Prints: 25
</code></pre>

<h3>Data Types</h3>
<ul>
<li><strong>String (str):</strong> Text data, enclosed in quotes
<pre><code>name = "Python"
message = 'Hello World'
</code></pre>
</li>
<li><strong>Integer (int):</strong> Whole numbers
<pre><code>age = 25
count = 100
</code></pre>
</li>
<li><strong>Float:</strong> Decimal numbers
<pre><code>price = 19.99
pi = 3.14159
</code></pre>
</li>
<li><strong>Boolean (bool):</strong> True or False
<pre><code>is_active = True
is_complete = False
</code></pre>
</li>
</ul>

<h3>Type Conversion</h3>
<pre><code># Convert string to integer
age = int("25")

# Convert integer to string
age_str = str(25)

# Convert to float
price = float("19.99")
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Operators and Expressions',
                'introduction': 'Master Python operators for arithmetic, comparison, and logical operations.',
                'content': '''<h2>Python Operators</h2>
<p>Operators are special symbols that perform operations on values and variables.</p>

<h3>Arithmetic Operators</h3>
<pre><code># Arithmetic operators perform mathematical operations

# Addition: adds two numbers together
result = 10 + 5  # result = 15

# Subtraction: subtracts the second number from the first
result = 10 - 5  # result = 5

# Multiplication: multiplies two numbers
result = 10 * 5  # result = 50

# Division: divides first number by second (returns float)
result = 10 / 5  # result = 2.0

# Floor Division: divides and rounds down to nearest integer
result = 10 // 3  # result = 3 (not 3.33)

# Modulus: returns the remainder after division
result = 10 % 3  # result = 1 (10 divided by 3 = 3 remainder 1)

# Exponentiation: raises first number to the power of second
result = 2 ** 3  # result = 8 (2 to the power of 3 = 2*2*2)
</code></pre>

<h3>Comparison Operators</h3>
<pre><code># Equal to
5 == 5  # True

# Not equal to
5 != 3  # True

# Greater than
5 > 3  # True

# Less than
3 < 5  # True

# Greater than or equal
5 >= 5  # True

# Less than or equal
3 <= 5  # True
</code></pre>

<h3>Logical Operators</h3>
<pre><code># AND
True and False  # False

# OR
True or False  # True

# NOT
not True  # False
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Control Structures: If/Else',
                'introduction': 'Learn how to make decisions in your programs using if, elif, and else statements.',
                'content': '''<h2>Conditional Statements</h2>
<p>Conditional statements allow your program to make decisions based on certain conditions.</p>

<h3>If Statement</h3>
<pre><code># If statements check conditions and execute code if condition is true

age = 18  # Set the age variable

# Check if age is greater than or equal to 18
if age >= 18:  # Condition: is age >= 18?
    print("You are an adult")  # This runs only if condition is True
</code></pre>

<h3>If-Else Statement</h3>
<pre><code>age = 16

if age >= 18:
    print("You are an adult")
else:
    print("You are a minor")
</code></pre>

<h3>If-Elif-Else Statement</h3>
<pre><code>score = 85

if score >= 90:
    grade = "A"
elif score >= 80:
    grade = "B"
elif score >= 70:
    grade = "C"
else:
    grade = "F"

print(f"Your grade is {grade}")
</code></pre>

<h3>Nested Conditionals</h3>
<pre><code>age = 20
has_license = True

if age >= 18:
    if has_license:
        print("You can drive")
    else:
        print("You need a license")
else:
    print("You are too young to drive")
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Loops: For and While',
                'introduction': 'Master loops to repeat code efficiently. Learn for loops, while loops, and loop control statements.',
                'content': '''<h2>Loops in Python</h2>
<p>Loops allow you to execute a block of code repeatedly.</p>

<h3>For Loop</h3>
<pre><code># For loops repeat code for each item in a collection

# Iterate over a list - loop through each item
fruits = ["apple", "banana", "orange"]  # List of fruits
for fruit in fruits:  # For each fruit in the fruits list
    print(fruit)  # Print the current fruit
# Output: apple, banana, orange (each on a new line)

# Using range() - generates a sequence of numbers
for i in range(5):  # Loop from 0 to 4 (5 times)
    print(i)  # Prints: 0, 1, 2, 3, 4

# Range with start and end - specify beginning and end
for i in range(1, 6):  # Loop from 1 to 5 (start at 1, stop before 6)
    print(i)  # Prints: 1, 2, 3, 4, 5
</code></pre>

<h3>While Loop</h3>
<pre><code># Count from 1 to 5
count = 1
while count <= 5:
    print(count)
    count += 1
</code></pre>

<h3>Loop Control Statements</h3>
<pre><code># Break - exit the loop
for i in range(10):
    if i == 5:
        break
    print(i)

# Continue - skip current iteration
for i in range(10):
    if i % 2 == 0:
        continue
    print(i)  # Prints only odd numbers
</code></pre>

<h3>Nested Loops</h3>
<pre><code># Print multiplication table
for i in range(1, 4):
    for j in range(1, 4):
        print(f"{i} x {j} = {i * j}")
</code></pre>''',
                'duration': '45_min'
            },
            {
                'title': 'Functions',
                'introduction': 'Learn to create reusable code blocks using functions. Understand parameters, return values, and scope.',
                'content': '''<h2>Functions in Python</h2>
<p>Functions are reusable blocks of code that perform a specific task.</p>

<h3>Defining Functions</h3>
<pre><code># Functions are reusable blocks of code
# Use 'def' keyword followed by function name and parentheses

def greet():  # Define a function named 'greet'
    print("Hello, World!")  # Code inside the function

# Call the function - execute the code inside
greet()  # This runs the function and prints "Hello, World!"
</code></pre>

<h3>Functions with Parameters</h3>
<pre><code># Functions can accept parameters (inputs) to make them flexible

def greet(name):  # 'name' is a parameter - a variable for the input
    print(f"Hello, {name}!")  # Use the parameter in the function
    # f-string allows us to insert variables into strings

# Call the function with different values
greet("John")   # Pass "John" as the name parameter
greet("Alice")  # Pass "Alice" as the name parameter
# Output: Hello, John! and Hello, Alice!
</code></pre>

<h3>Functions with Return Values</h3>
<pre><code># Functions can return values using the 'return' keyword

def add(a, b):  # Function takes two parameters: a and b
    return a + b  # Return the sum of a and b
    # 'return' sends the value back to where the function was called

# Call the function and store the returned value
result = add(5, 3)  # Pass 5 and 3, get back 8
print(result)  # Prints: 8
</code></pre>

<h3>Default Parameters</h3>
<pre><code>def greet(name, greeting="Hello"):
    print(f"{greeting}, {name}!")

greet("John")  # Hello, John!
greet("Alice", "Hi")  # Hi, Alice!
</code></pre>

<h3>Variable Scope</h3>
<pre><code># Global variable
x = 10

def my_function():
    # Local variable
    y = 5
    print(x)  # Can access global
    print(y)  # Local variable

my_function()
print(x)  # Global variable
# print(y)  # Error! y is not defined
</code></pre>''',
                'duration': '45_min'
            },
            {
                'title': 'Data Structures: Lists and Dictionaries',
                'introduction': 'Explore Python\'s powerful data structures: lists, dictionaries, tuples, and sets.',
                'content': '''<h2>Lists</h2>
<p>Lists are ordered, mutable collections of items.</p>

<pre><code># Lists store multiple items in order
# Create a list using square brackets []
fruits = ["apple", "banana", "orange"]  # List with 3 items

# Access elements using index (starts at 0)
print(fruits[0])   # apple (first item, index 0)
print(fruits[1])   # banana (second item, index 1)
print(fruits[-1])  # orange (last element, -1 means "from the end")

# Modify elements - change value at specific index
fruits[1] = "grape"  # Change banana to grape

# Add elements
fruits.append("mango")      # Add "mango" to the end of the list
fruits.insert(1, "kiwi")    # Insert "kiwi" at index 1 (pushes others right)

# Remove elements
fruits.remove("apple")      # Remove "apple" from the list
fruits.pop()                # Remove and return the last element
</code></pre>

<h2>Dictionaries</h2>
<p>Dictionaries store key-value pairs.</p>

<pre><code># Dictionaries store data as key-value pairs
# Create a dictionary using curly braces {}
student = {
    "name": "John",    # "name" is the key, "John" is the value
    "age": 20,         # "age" is the key, 20 is the value
    "grade": "A"       # "grade" is the key, "A" is the value
}

# Access values using the key
print(student["name"])      # John (get value for key "name")
print(student.get("age"))   # 20 (safer way - returns None if key doesn't exist)

# Add/Modify - add new key-value pair or change existing value
student["email"] = "john@example.com"  # Add new key "email"
student["age"] = 21                    # Modify existing value

# Remove - delete a key-value pair
del student["grade"]  # Remove the "grade" key and its value
</code></pre>

<h2>Tuples</h2>
<pre><code># Tuples are immutable
coordinates = (10, 20)
print(coordinates[0])  # 10
</code></pre>

<h2>Sets</h2>
<pre><code># Sets store unique values
numbers = {1, 2, 3, 3, 4}
print(numbers)  # {1, 2, 3, 4}
</code></pre>''',
                'duration': '45_min'
            },
            {
                'title': 'Object-Oriented Programming',
                'introduction': 'Introduction to OOP concepts: classes, objects, inheritance, and encapsulation.',
                'content': '''<h2>Classes and Objects</h2>
<p>Python is an object-oriented programming language. Classes are blueprints for creating objects.</p>

<pre><code># Classes define the structure and behavior of objects
# Define a class using the 'class' keyword
class Dog:
    # __init__ is a special method called when creating an object
    def __init__(self, name, breed):  # self refers to the object being created
        self.name = name      # Store name as an attribute of the object
        self.breed = breed    # Store breed as an attribute of the object
    
    # Methods are functions that belong to the class
    def bark(self):  # Method that returns a string
        return f"{self.name} says Woof!"  # Use self.name to access the object's name

# Create objects (instances) of the Dog class
dog1 = Dog("Buddy", "Golden Retriever")  # Create first dog object
dog2 = Dog("Max", "German Shepherd")     # Create second dog object

# Call methods on the objects
print(dog1.bark())  # Output: Buddy says Woof!
print(dog2.bark())  # Output: Max says Woof!
</code></pre>

<h3>Inheritance</h3>
<pre><code>class Animal:
    def __init__(self, name):
        self.name = name
    
    def speak(self):
        pass

class Dog(Animal):
    def speak(self):
        return f"{self.name} barks"

class Cat(Animal):
    def speak(self):
        return f"{self.name} meows"

dog = Dog("Buddy")
cat = Cat("Whiskers")
print(dog.speak())
print(cat.speak())
</code></pre>

<h3>Encapsulation</h3>
<pre><code>class BankAccount:
    def __init__(self, balance):
        self.__balance = balance  # Private attribute
    
    def deposit(self, amount):
        self.__balance += amount
    
    def get_balance(self):
        return self.__balance
</code></pre>''',
                'duration': '1_hour'
            },
            {
                'title': 'File Handling',
                'introduction': 'Learn to read from and write to files in Python.',
                'content': '''<h2>Working with Files</h2>
<p>Python makes it easy to work with files.</p>

<h3>Writing to a File</h3>
<pre><code># File operations use the 'with' statement for automatic cleanup
# "w" mode opens file for writing (creates new file or overwrites existing)

with open("example.txt", "w") as file:  # Open file in write mode
    file.write("Hello, World!")         # Write text to the file
    file.write("\\nThis is a new line")  # \\n creates a new line
# File automatically closes when exiting the 'with' block
</code></pre>

<h3>Reading from a File</h3>
<pre><code># "r" mode opens file for reading

# Read entire file at once
with open("example.txt", "r") as file:  # Open file in read mode
    content = file.read()                # Read all content into a string
    print(content)                       # Print the entire content

# Read line by line (more memory efficient for large files)
with open("example.txt", "r") as file:
    for line in file:           # Loop through each line
        print(line.strip())      # strip() removes newline characters
</code></pre>

<h3>Appending to a File</h3>
<pre><code># Append mode
with open("example.txt", "a") as file:
    file.write("\\nThis is appended text")
</code></pre>

<h3>Working with JSON</h3>
<pre><code>import json

# Write JSON
data = {"name": "John", "age": 30}
with open("data.json", "w") as file:
    json.dump(data, file)

# Read JSON
with open("data.json", "r") as file:
    data = json.load(file)
    print(data)
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Error Handling and Exceptions',
                'introduction': 'Learn to handle errors gracefully using try-except blocks.',
                'content': '''<h2>Exception Handling</h2>
<p>Python uses try-except blocks to handle errors.</p>

<pre><code># Basic exception handling
try:
    result = 10 / 0
except ZeroDivisionError:
    print("Cannot divide by zero!")
</code></pre>

<h3>Multiple Exceptions</h3>
<pre><code>try:
    number = int(input("Enter a number: "))
    result = 10 / number
except ValueError:
    print("Invalid input! Please enter a number.")
except ZeroDivisionError:
    print("Cannot divide by zero!")
except Exception as e:
    print(f"An error occurred: {e}")
</code></pre>

<h3>Finally Block</h3>
<pre><code>try:
    file = open("example.txt", "r")
    content = file.read()
except FileNotFoundError:
    print("File not found!")
finally:
    file.close()  # Always executed
</code></pre>

<h3>Raising Exceptions</h3>
<pre><code>def check_age(age):
    if age < 0:
        raise ValueError("Age cannot be negative")
    if age < 18:
        raise ValueError("Must be 18 or older")
    return True

try:
    check_age(-5)
except ValueError as e:
    print(e)
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Working with Libraries',
                'introduction': 'Learn to use Python\'s extensive library ecosystem including popular packages.',
                'content': '''<h2>Python Libraries</h2>
<p>Python has a vast ecosystem of libraries for various tasks.</p>

<h3>Installing Packages</h3>
<pre><code># Using pip
# pip install requests
</code></pre>

<h3>Using the requests Library</h3>
<pre><code>import requests

response = requests.get("https://api.github.com")
print(response.status_code)
print(response.json())
</code></pre>

<h3>Using datetime</h3>
<pre><code>from datetime import datetime, timedelta

# Current date and time
now = datetime.now()
print(now)

# Format date
formatted = now.strftime("%Y-%m-%d %H:%M:%S")
print(formatted)

# Add days
future = now + timedelta(days=7)
print(future)
</code></pre>

<h3>Using random</h3>
<pre><code>import random

# Random number
number = random.randint(1, 10)
print(number)

# Random choice
fruits = ["apple", "banana", "orange"]
choice = random.choice(fruits)
print(choice)
</code></pre>

<h3>Popular Python Libraries</h3>
<ul>
<li><strong>NumPy:</strong> Numerical computing</li>
<li><strong>Pandas:</strong> Data analysis</li>
<li><strong>Matplotlib:</strong> Data visualization</li>
<li><strong>Django/Flask:</strong> Web development</li>
<li><strong>BeautifulSoup:</strong> Web scraping</li>
</ul>''',
                'duration': '45_min'
            }
        ]
        
        # Create Python lessons
        for lesson_data in python_lessons:
            lesson, created = Lesson.objects.get_or_create(
                course=python_course,
                title=lesson_data['title'],
                defaults={
                    'introduction': lesson_data['introduction'],
                    'content': lesson_data['content'],
                    'duration': lesson_data['duration']
                }
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  Created lesson: {lesson.title}'))
        
        # JavaScript Lessons
        js_lessons = [
            {
                'title': 'Introduction to JavaScript',
                'introduction': 'Get started with JavaScript! Learn what JavaScript is, its role in web development, and how to write your first program.',
                'content': '''<h2>What is JavaScript?</h2>
<p>JavaScript is a high-level, interpreted programming language that is one of the core technologies of the World Wide Web, alongside HTML and CSS. JavaScript enables interactive web pages and is an essential part of web applications.</p>

<h3>Why Learn JavaScript?</h3>
<ul>
<li><strong>Universal Language:</strong> Runs in all modern browsers</li>
<li><strong>Versatile:</strong> Used for frontend, backend (Node.js), and mobile apps</li>
<li><strong>High Demand:</strong> One of the most sought-after skills in tech</li>
<li><strong>Rich Ecosystem:</strong> Thousands of libraries and frameworks</li>
</ul>

<h3>Your First JavaScript Program</h3>
<pre><code>// This is a comment - it explains what the code does
// Comments in JavaScript start with // for single-line comments

// The console.log() function displays text in the browser console
console.log("Hello, World!");  // This prints "Hello, World!" to the console
</code></pre>
<p>This simple program prints "Hello, World!" to the browser console. The <code>console.log()</code> function is used to display output. Comments (lines starting with //) explain what the code does.</p>

<h3>Where to Write JavaScript</h3>
<ul>
<li>In HTML files using <code>&lt;script&gt;</code> tags</li>
<li>In separate .js files</li>
<li>In browser console</li>
</ul>''',
                'duration': '30_min'
            },
            {
                'title': 'Variables and Data Types',
                'introduction': 'Learn about variables in JavaScript including var, let, const, and the different data types.',
                'content': '''<h2>Variables in JavaScript</h2>
<p>Variables are containers for storing data values. JavaScript has three ways to declare variables.</p>

<h3>Variable Declaration</h3>
<pre><code>// JavaScript has three ways to declare variables

// Using var (older way, function-scoped)
var name = "John";  // Can be redeclared and reassigned

// Using let (block-scoped, modern way)
let age = 25;  // Can be reassigned but not redeclared in same scope

// Using const (constant, cannot be reassigned)
const PI = 3.14159;  // Value cannot change after declaration
// PI = 3.14;  // This would cause an error!
</code></pre>

<h3>Data Types</h3>
<ul>
<li><strong>String:</strong> Text data
<pre><code>let name = "JavaScript";
let message = 'Hello World';
</code></pre>
</li>
<li><strong>Number:</strong> Both integers and floats
<pre><code>let age = 25;
let price = 19.99;
</code></pre>
</li>
<li><strong>Boolean:</strong> true or false
<pre><code>let isActive = true;
let isComplete = false;
</code></pre>
</li>
<li><strong>Undefined:</strong> Variable declared but not assigned
<pre><code>let x;
console.log(x);  // undefined
</code></pre>
</li>
<li><strong>Null:</strong> Intentional absence of value
<pre><code>let data = null;
</code></pre>
</li>
<li><strong>Object:</strong> Collection of key-value pairs
<pre><code>let person = {
    name: "John",
    age: 25
};
</code></pre>
</li>
<li><strong>Array:</strong> List of values
<pre><code>let fruits = ["apple", "banana", "orange"];
</code></pre>
</li>
</ul>

<h3>Type Conversion</h3>
<pre><code>// String to Number
let num = Number("25");
let num2 = parseInt("25");
let num3 = parseFloat("25.5");

// Number to String
let str = String(25);
let str2 = (25).toString();
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Operators and Expressions',
                'introduction': 'Master JavaScript operators for arithmetic, comparison, logical operations, and more.',
                'content': '''<h2>JavaScript Operators</h2>
<p>Operators perform operations on values and variables.</p>

<h3>Arithmetic Operators</h3>
<pre><code>// Arithmetic operators perform mathematical calculations

let a = 10;  // First number
let b = 5;   // Second number

console.log(a + b);  // 15 - Addition: adds two numbers
console.log(a - b);  // 5 - Subtraction: subtracts second from first
console.log(a * b);  // 50 - Multiplication: multiplies two numbers
console.log(a / b);  // 2 - Division: divides first by second
console.log(a % b);  // 0 - Modulus: returns remainder after division
console.log(a ** b); // 100000 - Exponentiation: a to the power of b
</code></pre>

<h3>Comparison Operators</h3>
<pre><code>console.log(5 == 5);   // true (loose equality)
console.log(5 === 5);  // true (strict equality)
console.log(5 != 3);   // true
console.log(5 !== "5"); // true
console.log(5 > 3);    // true
console.log(5 < 3);    // false
console.log(5 >= 5);   // true
console.log(5 <= 3);   // false
</code></pre>

<h3>Logical Operators</h3>
<pre><code>console.log(true && false);  // false (AND)
console.log(true || false);  // true (OR)
console.log(!true);          // false (NOT)
</code></pre>

<h3>Assignment Operators</h3>
<pre><code>let x = 10;
x += 5;  // x = x + 5
x -= 3;  // x = x - 3
x *= 2;  // x = x * 2
x /= 2;  // x = x / 2
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Control Flow: If/Else and Switch',
                'introduction': 'Learn to make decisions in your JavaScript programs using conditional statements.',
                'content': '''<h2>Conditional Statements</h2>
<p>Conditional statements control the flow of execution based on conditions.</p>

<h3>If Statement</h3>
<pre><code>// If statements execute code only when a condition is true

let age = 18;  // Set the age variable

// Check if age is greater than or equal to 18
if (age >= 18) {  // Condition in parentheses
    console.log("You are an adult");  // Code in curly braces runs if condition is true
}
</code></pre>

<h3>If-Else Statement</h3>
<pre><code>let age = 16;

if (age >= 18) {
    console.log("You are an adult");
} else {
    console.log("You are a minor");
}
</code></pre>

<h3>If-Else If-Else Statement</h3>
<pre><code>let score = 85;
let grade;

if (score >= 90) {
    grade = "A";
} else if (score >= 80) {
    grade = "B";
} else if (score >= 70) {
    grade = "C";
} else {
    grade = "F";
}

console.log(`Your grade is ${grade}`);
</code></pre>

<h3>Ternary Operator</h3>
<pre><code>let age = 20;
let status = age >= 18 ? "adult" : "minor";
console.log(status);
</code></pre>

<h3>Switch Statement</h3>
<pre><code>let day = "Monday";

switch(day) {
    case "Monday":
        console.log("Start of work week");
        break;
    case "Friday":
        console.log("Weekend is coming!");
        break;
    default:
        console.log("Regular day");
}
</code></pre>''',
                'duration': '30_min'
            },
            {
                'title': 'Loops: For, While, and Do-While',
                'introduction': 'Master loops to repeat code efficiently. Learn different types of loops in JavaScript.',
                'content': '''<h2>Loops in JavaScript</h2>
<p>Loops execute a block of code repeatedly.</p>

<h3>For Loop</h3>
<pre><code>// Basic for loop
for (let i = 0; i < 5; i++) {
    console.log(i);  // 0, 1, 2, 3, 4
}

// Loop through array
let fruits = ["apple", "banana", "orange"];
for (let i = 0; i < fruits.length; i++) {
    console.log(fruits[i]);
}

// For...of loop (ES6)
for (let fruit of fruits) {
    console.log(fruit);
}

// For...in loop (for objects)
let person = {name: "John", age: 25};
for (let key in person) {
    console.log(key + ": " + person[key]);
}
</code></pre>

<h3>While Loop</h3>
<pre><code>let count = 1;
while (count <= 5) {
    console.log(count);
    count++;
}
</code></pre>

<h3>Do-While Loop</h3>
<pre><code>let count = 1;
do {
    console.log(count);
    count++;
} while (count <= 5);
</code></pre>

<h3>Loop Control</h3>
<pre><code>// Break - exit loop
for (let i = 0; i < 10; i++) {
    if (i === 5) break;
    console.log(i);
}

// Continue - skip iteration
for (let i = 0; i < 10; i++) {
    if (i % 2 === 0) continue;
    console.log(i);  // Only odd numbers
}
</code></pre>''',
                'duration': '45_min'
            },
            {
                'title': 'Functions',
                'introduction': 'Learn to create reusable code blocks using functions. Understand function declarations, expressions, and arrow functions.',
                'content': '''<h2>Functions in JavaScript</h2>
<p>Functions are reusable blocks of code that perform specific tasks.</p>

<h3>Function Declaration</h3>
<pre><code>// Functions are reusable blocks of code
// Declare a function using the 'function' keyword

function greet() {  // Function name is 'greet', no parameters
    console.log("Hello, World!");  // Code inside the function
}

// Call the function to execute its code
greet();  // This runs the function and prints "Hello, World!"
</code></pre>

<h3>Functions with Parameters</h3>
<pre><code>// Functions can accept parameters (inputs) to make them flexible

function greet(name) {  // 'name' is a parameter - a variable for the input
    console.log(`Hello, ${name}!`);  // Template literal (backticks) allows variable insertion
}

// Call the function with different values
greet("John");   // Pass "John" as the name parameter
greet("Alice");  // Pass "Alice" as the name parameter
// Output: Hello, John! and Hello, Alice!
</code></pre>

<h3>Functions with Return Values</h3>
<pre><code>// Functions can return values using the 'return' keyword

function add(a, b) {  // Function takes two parameters: a and b
    return a + b;     // Return the sum of a and b
    // 'return' sends the value back to where the function was called
}

// Call the function and store the returned value
let result = add(5, 3);  // Pass 5 and 3, get back 8
console.log(result);     // Prints: 8
</code></pre>

<h3>Function Expressions</h3>
<pre><code>const multiply = function(a, b) {
    return a * b;
};

console.log(multiply(4, 5));  // 20
</code></pre>

<h3>Arrow Functions (ES6)</h3>
<pre><code>// Arrow function
const divide = (a, b) => {
    return a / b;
};

// Shorter syntax
const square = x => x * x;

console.log(divide(10, 2));  // 5
console.log(square(5));       // 25
</code></pre>

<h3>Default Parameters</h3>
<pre><code>function greet(name = "Guest") {
    console.log(`Hello, ${name}!`);
}

greet();        // Hello, Guest!
greet("John");  // Hello, John!
</code></pre>

<h3>Rest Parameters</h3>
<pre><code>function sum(...numbers) {
    return numbers.reduce((a, b) => a + b, 0);
}

console.log(sum(1, 2, 3, 4, 5));  // 15
</code></pre>''',
                'duration': '45_min'
            },
            {
                'title': 'Arrays and Array Methods',
                'introduction': 'Master JavaScript arrays and powerful array methods for data manipulation.',
                'content': '''<h2>Arrays in JavaScript</h2>
<p>Arrays are used to store multiple values in a single variable.</p>

<h3>Creating Arrays</h3>
<pre><code>// Arrays store multiple values in order
// Array literal - most common way
let fruits = ["apple", "banana", "orange"];  // Array with 3 string elements

// Using Array constructor - less common
let numbers = new Array(1, 2, 3, 4, 5);  // Array with 5 number elements
</code></pre>

<h3>Accessing Array Elements</h3>
<pre><code>// Access array elements using index (starts at 0)
let fruits = ["apple", "banana", "orange"];

console.log(fruits[0]);      // apple (first element, index 0)
console.log(fruits[1]);      // banana (second element, index 1)
console.log(fruits.length);  // 3 (number of elements in array)
</code></pre>

<h3>Array Methods</h3>
<pre><code>let fruits = ["apple", "banana"];

// Add elements
fruits.push("orange");        // Add to end
fruits.unshift("grape");      // Add to beginning

// Remove elements
fruits.pop();                 // Remove from end
fruits.shift();               // Remove from beginning

// Find index
let index = fruits.indexOf("banana");

// Slice (copy portion)
let someFruits = fruits.slice(1, 3);

// Splice (modify array)
fruits.splice(1, 1, "mango"); // Remove 1 element at index 1, add "mango"
</code></pre>

<h3>Array Iteration Methods</h3>
<pre><code>let numbers = [1, 2, 3, 4, 5];

// forEach
numbers.forEach(num => console.log(num));

// map (creates new array)
let doubled = numbers.map(num => num * 2);

// filter (creates new array)
let evens = numbers.filter(num => num % 2 === 0);

// reduce
let sum = numbers.reduce((acc, num) => acc + num, 0);

// find
let found = numbers.find(num => num > 3);
</code></pre>''',
                'duration': '45_min'
            },
            {
                'title': 'Objects and Object-Oriented Programming',
                'introduction': 'Learn to work with objects, create classes, and understand OOP concepts in JavaScript.',
                'content': '''<h2>Objects in JavaScript</h2>
<p>Objects are collections of key-value pairs.</p>

<h3>Creating Objects</h3>
<pre><code>// Objects store data as key-value pairs
// Object literal - most common way
let person = {
    name: "John",      // "name" is the key, "John" is the value
    age: 25,           // "age" is the key, 25 is the value
    city: "New York"   // "city" is the key, "New York" is the value
};

// Access properties using dot notation or bracket notation
console.log(person.name);      // John (dot notation - most common)
console.log(person["age"]);    // 25 (bracket notation - useful for dynamic keys)

// Add new properties
person.email = "john@example.com";  // Add new key-value pair

// Delete properties
delete person.city;  // Remove the "city" property
</code></pre>

<h3>Object Methods</h3>
<pre><code>let person = {
    name: "John",
    age: 25,
    greet: function() {
        return `Hello, I'm ${this.name}`;
    }
};

console.log(person.greet());
</code></pre>

<h3>Classes (ES6)</h3>
<pre><code>// Classes define the structure and behavior of objects (ES6 syntax)

class Person {
    // Constructor is called when creating a new object
    constructor(name, age) {  // Parameters for creating a Person
        this.name = name;  // 'this' refers to the object being created
        this.age = age;    // Store values as properties of the object
    }
    
    // Methods are functions that belong to the class
    greet() {
        return `Hello, I'm ${this.name}`;  // Use this.name to access object's name
    }
}

// Create an object (instance) of the Person class
let person = new Person("John", 25);  // Call constructor with "John" and 25
console.log(person.greet());          // Output: Hello, I'm John
</code></pre>

<h3>Inheritance</h3>
<pre><code>class Student extends Person {
    constructor(name, age, grade) {
        super(name, age);
        this.grade = grade;
    }
    
    study() {
        return `${this.name} is studying`;
    }
}

let student = new Student("Alice", 20, "A");
console.log(student.greet());
console.log(student.study());
</code></pre>''',
                'duration': '1_hour'
            },
            {
                'title': 'DOM Manipulation',
                'introduction': 'Learn to interact with HTML elements using JavaScript. Master DOM selection, manipulation, and event handling.',
                'content': '''<h2>Document Object Model (DOM)</h2>
<p>The DOM represents the HTML document as a tree of objects that JavaScript can manipulate.</p>

<h3>Selecting Elements</h3>
<pre><code>// DOM methods help you find and work with HTML elements

// Select by ID - returns single element
let element = document.getElementById("myId");  // Find element with id="myId"

// Select by class - returns collection of elements
let elements = document.getElementsByClassName("myClass");  // All elements with class="myClass"

// Select by tag name - returns collection
let paragraphs = document.getElementsByTagName("p");  // All &lt;p&gt; elements

// Modern selectors (querySelector) - more flexible
let element = document.querySelector("#myId");        // First element matching CSS selector
let elements = document.querySelectorAll(".myClass"); // All elements matching selector
</code></pre>

<h3>Modifying Content</h3>
<pre><code>// Change text content
element.textContent = "New text";

// Change HTML
element.innerHTML = "<strong>Bold text</strong>";

// Change attributes
element.setAttribute("class", "new-class");
element.id = "newId";
</code></pre>

<h3>Creating and Adding Elements</h3>
<pre><code>// Create element
let newDiv = document.createElement("div");
newDiv.textContent = "New element";

// Add to page
document.body.appendChild(newDiv);

// Insert before
let parent = document.getElementById("parent");
parent.insertBefore(newDiv, parent.firstChild);
</code></pre>

<h3>Event Listeners</h3>
<pre><code>// Add click event
let button = document.getElementById("myButton");
button.addEventListener("click", function() {
    console.log("Button clicked!");
});

// Multiple events
button.addEventListener("mouseenter", function() {
    button.style.backgroundColor = "blue";
});
</code></pre>

<h3>Common Events</h3>
<ul>
<li><code>click</code> - Mouse click</li>
<li><code>mouseenter</code> - Mouse enters element</li>
<li><code>mouseleave</code> - Mouse leaves element</li>
<li><code>keydown</code> - Key pressed</li>
<li><code>submit</code> - Form submitted</li>
<li><code>change</code> - Input value changed</li>
</ul>''',
                'duration': '1_hour'
            },
            {
                'title': 'Asynchronous JavaScript',
                'introduction': 'Learn about asynchronous programming with callbacks, promises, and async/await.',
                'content': '''<h2>Asynchronous JavaScript</h2>
<p>JavaScript is single-threaded but can handle asynchronous operations.</p>

<h3>Callbacks</h3>
<pre><code>function fetchData(callback) {
    setTimeout(() => {
        callback("Data received");
    }, 1000);
}

fetchData(function(data) {
    console.log(data);
});
</code></pre>

<h3>Promises</h3>
<pre><code>// Promises handle asynchronous operations
// A Promise represents a value that may be available now or in the future

let promise = new Promise((resolve, reject) => {
    // Promise executor function
    let success = true;  // Simulate success/failure
    if (success) {
        resolve("Operation successful");  // Call resolve if operation succeeds
    } else {
        reject("Operation failed");       // Call reject if operation fails
    }
});

// Handle the promise result
promise
    .then(result => console.log(result))   // Runs if promise resolves (success)
    .catch(error => console.log(error));   // Runs if promise rejects (error)
</code></pre>

<h3>Async/Await</h3>
<pre><code>async function fetchData() {
    try {
        let response = await fetch("https://api.example.com/data");
        let data = await response.json();
        console.log(data);
    } catch (error) {
        console.log("Error:", error);
    }
}

fetchData();
</code></pre>

<h3>Fetch API</h3>
<pre><code>// GET request
fetch("https://api.example.com/data")
    .then(response => response.json())
    .then(data => console.log(data))
    .catch(error => console.log("Error:", error));

// POST request
fetch("https://api.example.com/data", {
    method: "POST",
    headers: {
        "Content-Type": "application/json"
    },
    body: JSON.stringify({name: "John", age: 25})
})
    .then(response => response.json())
    .then(data => console.log(data));
</code></pre>''',
                'duration': '1_hour'
            }
        ]
        
        # Create JavaScript lessons
        for lesson_data in js_lessons:
            lesson, created = Lesson.objects.get_or_create(
                course=js_course,
                title=lesson_data['title'],
                defaults={
                    'introduction': lesson_data['introduction'],
                    'content': lesson_data['content'],
                    'duration': lesson_data['duration']
                }
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  Created lesson: {lesson.title}'))
        
        # Create badges for courses
        python_badge, created = CourseBadge.objects.get_or_create(
            course=python_course,
            defaults={
                'name': 'Python Master',
                'description': 'Successfully completed the Python Programming course!',
                'icon': 'code',
                'color': 'blue'
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'  Created badge: {python_badge.name}'))
        
        js_badge, created = CourseBadge.objects.get_or_create(
            course=js_course,
            defaults={
                'name': 'JavaScript Expert',
                'description': 'Successfully completed the JavaScript Programming course!',
                'icon': 'code',
                'color': 'yellow'
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'  Created badge: {js_badge.name}'))
        
        self.stdout.write(self.style.SUCCESS('\nSuccessfully created Python and JavaScript courses with lessons and badges!'))
        self.stdout.write(self.style.WARNING('\nNote: You\'ll need to upload course thumbnail images manually:'))
        self.stdout.write(self.style.WARNING('   - Python: Upload the Python logo image'))
        self.stdout.write(self.style.WARNING('   - JavaScript: Upload the JavaScript logo image'))
        self.stdout.write(self.style.WARNING('\n   Go to: /admin/courses/course/ to upload thumbnails'))

