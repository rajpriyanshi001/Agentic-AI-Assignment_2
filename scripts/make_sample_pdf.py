"""Builds sample_docs/os_process_scheduling.pdf (2 pages) so the app can show
page-level citations from a PDF. Author: Priyanshi Raj

Run: python scripts/make_sample_pdf.py   (needs: pip install reportlab)
"""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent.parent / "sample_docs" / "os_process_scheduling.pdf"

PAGE1 = [
    ("h", "Operating Systems - Unit 4: CPU Scheduling"),
    ("p", "Sample course material for the Study Material & Quiz Generator, prepared by Priyanshi Raj."),
    ("h2", "Processes"),
    ("p", "A process is a program in execution. The operating system keeps information about each process in a "
          "process control block. A process control block is a data structure that stores the state, program counter, "
          "registers and scheduling information of a process. A process moves between the new, ready, running, waiting "
          "and terminated states during its life."),
    ("p", "The CPU scheduler is the part of the operating system that selects which ready process runs next on the CPU. "
          "A context switch is the act of saving the state of the running process and loading the state of the next "
          "process. Context switches are pure overhead because no useful work is done while switching."),
    ("h2", "Scheduling criteria"),
    ("p", "Turnaround time is the total time from the submission of a process to its completion. Waiting time is the "
          "total time a process spends in the ready queue. Response time is the time from submission until the process "
          "first gets the CPU. A good scheduler tries to maximise CPU utilisation and throughput while keeping waiting "
          "time and response time low."),
]
PAGE2 = [
    ("h2", "Scheduling algorithms"),
    ("p", "First-Come, First-Served (FCFS) is a non-preemptive algorithm that runs processes in the order they arrive. "
          "FCFS can suffer from the convoy effect, in which short processes wait behind one long process."),
    ("p", "Shortest Job First (SJF) is an algorithm that runs the process with the smallest next CPU burst. SJF gives the "
          "minimum average waiting time for a given set of processes, but the length of the next burst must be predicted."),
    ("p", "Round Robin is a preemptive algorithm that gives each process a fixed time slice called a time quantum. "
          "If the time quantum is very large, Round Robin behaves like FCFS. If the time quantum is very small, the "
          "system spends too much time on context switches."),
    ("p", "Priority scheduling is an algorithm that runs the process with the highest priority first. Starvation is a "
          "problem in which a low-priority process waits indefinitely. Aging is a technique that gradually increases the "
          "priority of processes that wait for a long time, which prevents starvation."),
    ("h2", "Worked example"),
    ("p", "Three processes P1, P2 and P3 arrive at time 0 with CPU bursts of 24, 3 and 3 milliseconds. With FCFS in the "
          "order P1, P2, P3 the waiting times are 0, 24 and 27 milliseconds, so the average waiting time is 17 "
          "milliseconds. With SJF the order is P2, P3, P1, the waiting times are 0, 3 and 6 milliseconds, and the average "
          "waiting time is 3 milliseconds."),
]


def build() -> None:
    ss = getSampleStyleSheet()
    style = {"h": ss["Title"], "h2": ss["Heading2"], "p": ss["BodyText"]}
    story = []
    for i, page in enumerate((PAGE1, PAGE2)):
        for kind, text in page:
            story += [Paragraph(text, style[kind]), Spacer(1, 6)]
        if i == 0:
            story.append(PageBreak())
    SimpleDocTemplate(str(OUT), pagesize=A4, title="CPU Scheduling", author="Priyanshi Raj").build(story)
    print("wrote", OUT)


if __name__ == "__main__":
    build()
