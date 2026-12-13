from resume_analyzer.readers import read_resume, ReaderError

result = read_resume("resumes/my_resume.pdf")
print("type:", result.file_type)
print("pages:", result.page_count)
print("chars:", len(result.text))
print("links:", result.links)
print("warnings:", result.warnings)
print("--- first 300 chars ---")
print(result.text[:300])

# things that must fail cleanly, not crash with a traceback
for bad in ["resumes/does_not_exist.pdf", "README.md"]:
    try:
        read_resume(bad)
    except ReaderError as e:
        print("Rejected as expected:", e)