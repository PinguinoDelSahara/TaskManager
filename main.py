import sys
import json
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QVBoxLayout, QPushButton,QMainWindow, QProgressBar , QCheckBox, QHBoxLayout, QDialog, QLineEdit, QSpinBox, QMenu
from PySide6.QtCore import Signal, QTimer,Qt

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.worked_seconds = 0
        self.short_break_count = 0
        self.active_task = None
        self.break_requested = False
        self.config = self.LoadConfig()
        if "worked_seconds_total" not in self.config:
            self.config["worked_seconds_total"] = 0

        self.setWindowTitle("TaskManager")
        self.resize(800,600)

        central_Widget = QWidget()
        self.setCentralWidget(central_Widget)

        layout = QVBoxLayout()
        central_Widget.setLayout(layout)
        button = QPushButton("Añadir tarea")

        menu_button = QPushButton("⋮")
        menu_button.setFixedSize(35,35)

        self.menu = QMenu(self)

        config_action = self.menu.addAction("Configuracion")
        config_action.triggered.connect(self.OpenConfig)

        menu_button.clicked.connect(lambda: self.menu.exec(menu_button.mapToGlobal(menu_button.rect().bottomLeft())))


        top_layout = QHBoxLayout()
        top_layout.addStretch()
        top_layout.addWidget(menu_button)


        title = QLabel("Tareas:")

        self.ToDo = ToDoWidget(self.config, self)
        self.LoadTasks()

        self.Doing = DoingWidget()
        self.MadeIt = MadeItWidget()

        layout.addLayout(top_layout)
        layout.setSpacing(5)
        layout.addWidget(title)
        layout.addWidget(self.ToDo)
        layout.addWidget(self.Doing)
        layout.addWidget(self.MadeIt)
        layout.addWidget(button)
        layout.addStretch()

        button.clicked.connect(self.AddTask)

    def AddTask(self):
        dialog = TaskDialog()
        if dialog.exec():
            name = dialog.name_input.text()
            time = dialog.time_input.value()

            if not name.strip():
                return

            self.ToDo.AddTask(name,time)
            self.SaveTask()

    def SaveTask(self):
        data = self.ToDo.GetData()

        with open("tasks.json", "w", encoding="utf-8") as file:
            json.dump(data,file,indent=4,ensure_ascii=False)

    def closeEvent(self, event):
        self.SaveTask()
        event.accept()

    def LoadTasks(self):
        try:
            with open("tasks.json", "r", encoding="utf-8") as file:
                data = json.load(file)

        except FileNotFoundError:
            return

        for task_data in data:
            self.ToDo.AddTaskFromData(task_data)

    def OpenConfig(self):
        dialog = ConfigDialog(self.config)
        dialog.exec()

    def LoadConfig(self):
            try:
                with open("config.json", "r", encoding="utf-8") as file:
                    return json.load(file)

            except FileNotFoundError:
                return {
                    "breaks_enabled": True,
                    "short_break_every": 25,
                    "short_break": 5,
                    "long_break": 15,
                    "long_break_every": 5,
                    "worked_seconds_total": 0
                }

    def AddWorkedTime(self,seconds):
        if not self.config["breaks_enabled"]:
            return

        if self.break_requested:
            return

        self.worked_seconds += seconds
        self.config["worked_seconds_total"] += seconds
        self.SaveConfig()

        short_break_seconds = self.config["short_break_every"] *60

        if self.worked_seconds >= short_break_seconds:
            self.worked_seconds = 0
            self.break_requested = True

            if self.active_task is not None:
                self.active_task.ToggleTimer()

            self.StartBreak()

    def StartBreak(self):
        self.short_break_count +=1

        short_breaks_remaining = (self.config["long_break_every"] - self.short_break_count)

        if self.short_break_count >= self.config["long_break_every"]:
            self.short_break_count = 0
            minutes = self.config["long_break"]
            long_break = True
        else:
            minutes = self.config["short_breaks"]
            long_break = False

        QApplication.beep()

        self.break_window = BreakDialog(
            minutes,
            long_break,
            self.EndBreak,
            short_breaks_remaining
        )
        self.break_window.exec()

    def SetActiveTask(self, task):
        self.active_task = task

    def EndBreak(self):
        self.break_requested = False

        if self.active_task is not None:
            self.active_task.ToggleTimer()

    def SaveConfig(self):
        with open("config.json", "w", encoding="utf-8") as file:
            json.dump(self.config, file, indent=4, ensure_ascii=False)

class ToDoWidget(QWidget):

    def __init__(self,config, main_window):
        super().__init__()

        self.tasks = []
        self.config = config
        self.main_window = main_window

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        text = QLabel("Por hacer:")

        self.layout.setContentsMargins(20,10,20,10)
        self.layout.setSpacing(5)
        self.layout.addWidget(text)
        self.layout.addStretch()

    def AddTask(self, Name, Time):
        task = TaskWidget(Name,Time, self.config)
        task.timer_running_changed.connect(self.main_window.SetActiveTask)
        task.worked_time.connect(self.main_window.AddWorkedTime)
        self.tasks.append(task)
        task.delete_requested.connect( lambda: self.RemoveTask(task))
        task.edit_requested.connect(lambda: self.EditTask(task))
        self.layout.addWidget(task)

    def RemoveTask(self, task):
        self.tasks.remove(task)
        self.layout.removeWidget(task)
        task.deleteLater()

    def EditTask(self, task):
        dialog = TaskDialog()

        dialog.name_input.setText(task.name_label.text())
        dialog.time_input.setValue(task.duration)
        dialog.button.setText("Guardar")

        if dialog.exec():
            name = dialog.name_input.text()
            time = dialog.time_input.value()

            task.name_label.setText(name)
            task.duration = time

    def GetData(self):
        return[
            task.GetData()
            for task in self.tasks
        ]

    def AddTaskFromData(self,data):
        task = TaskWidget(
            data["name"],
            data["duration"],
            self.config
        )
        task.worked_time.connect(self.main_window.AddWorkedTime)

        task.elapsed_seconds = data["elapsed_seconds"]
        task.timer_label.setText(task.FormatTime())
        if task.estimated_seconds > 0:
            progress = (task.elapsed_seconds / task.estimated_seconds) * 100
            task.progress.setValue(min(int(progress), 100))

        self.tasks.append(task)

        task.delete_requested.connect( lambda: self.RemoveTask(task))
        task.edit_requested.connect(lambda: self.EditTask(task))

        for subtask_data in data["subtasks"]:
            task.AddSubtaskFromData(subtask_data)

        self.layout.insertWidget(
            self.layout.count() - 1,
            task
        )

class DoingWidget(QWidget):
    def __init__(self):
        super().__init__()

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        text = QLabel("Doing:")

class MadeItWidget(QWidget):
    def __init__(self):
        super().__init__()

class TaskWidget(QWidget):
    delete_requested = Signal()
    edit_requested = Signal()
    worked_time = Signal(int)
    timer_running_changed = Signal(object)

    def __init__(self, TaskName, TaskDuration, config):
        super().__init__()
        self.config = config
        self.estimated_seconds = TaskDuration * 60
        self.elapsed_seconds = 0
        self.timer_running = False

        self.timer = QTimer()
        self.timer.timeout.connect(self.UpdateTimer)

        layout = QVBoxLayout()

        self.setLayout(layout)


        self.subtask_layout = QVBoxLayout()
        self.subtasks = []
        

        name_layout = QHBoxLayout()

        self.check_box = QCheckBox()
        self.duration = TaskDuration
        self.name_label = QLabel(TaskName)

        name_layout.setSpacing(5)
        name_layout.addWidget(self.check_box)
        name_layout.addWidget(self.name_label)
        name_layout.addStretch()

        self.progress = QProgressBar()
        self.progress.setValue(0)

        layout.setSpacing(10)
        layout.setContentsMargins(40,10,20,10)
        layout.addLayout(name_layout)
        layout.addWidget(self.progress)


        self.timer_label = QLabel()
        self.timer_label.setText(self.FormatTime())


        self.subtask_progress = QProgressBar()
        self.subtask_progress.setValue(0)

        buttons_layout = QHBoxLayout()

        self.init_button = QPushButton("Iniciar")
        self.init_button.released.connect(self.ToggleTimer)
        self.finish_button = QPushButton("Terminar")
        self.finish_button.released.connect(self.FinishTask)
        self.finish_button.setEnabled(False)
        edit_button = QPushButton("Editar")
        edit_button.clicked.connect(self.edit_requested.emit)
        delete_button = QPushButton("Eliminar")
        delete_button.clicked.connect(self.delete_requested.emit)

        buttons_layout.addWidget(self.init_button)
        buttons_layout.addWidget(self.finish_button)
        buttons_layout.addWidget(edit_button)
        buttons_layout.addWidget(delete_button)


        subtask_button = QPushButton("+ Añadir subtarea")
        subtask_button.clicked.connect(self.AddSubtask)

        layout.addWidget(self.timer_label)
        layout.addWidget(QLabel("Progreso subtareas:"))
        layout.addWidget(self.subtask_progress)
        layout.addLayout(self.subtask_layout)
        layout.addWidget(subtask_button)
        layout.addLayout(buttons_layout)

    def ToggleTimer(self):
        if self.timer.isActive():
            self.timer.stop()
            self.timer_running = False
            self.init_button.setText("Reanudar")
            self.timer_running_changed.emit(None)
        else:
            self.timer.start(1000)
            self.timer_running = True
            self.init_button.setText("Parar")
            self.finish_button.setEnabled(True)
            self.timer_running_changed.emit(self)

    def UpdateTimer(self):
        self.elapsed_seconds += 1
        self.worked_time.emit(1)

        if self.estimated_seconds > 0:
            progress = (self.elapsed_seconds/self.estimated_seconds) * 100
            self.progress.setValue(min(int(progress),100))
        self.timer_label.setText(self.FormatTime())

    def FormatTime(self):
        minutes = self.elapsed_seconds // 60
        seconds = self.elapsed_seconds % 60

        return f"{minutes:02d}:{seconds:02d}"

    def FinishTask(self):
        self.timer.stop()
        self.timer_running = False
        self.timer_label.setText(self.FormatTime())
        self.progress.setValue(100)
        self.init_button.setText("Terminado")
        self.init_button.setEnabled(False)
        self.finish_button.setEnabled(False)
        self.check_box.setChecked(True)

    def AddSubtask(self):
        dialog = SubTaskDialog(max_weight=100-sum(subtask.weight for subtask in self.subtasks))

        if dialog.exec():
            name = dialog.name_input.text()
            weight = dialog.weight_input.value()
            subtask = SubTaskWidget(name,weight) 
            self.subtasks.append(subtask)
            self.subtask_layout.addWidget(subtask)
            subtask.completed_changed.connect(self.UpdateSubtaskProgress)
            subtask.deleted_request.connect(lambda: self.DeleteSubtask(subtask))
            subtask.edit_requested.connect(lambda: self.EditSubtask(subtask))

    def UpdateSubtaskProgress(self):
        if len(self.subtasks) == 0:
            self.subtask_progress.setValue(0)
            return
        completed = 0

        for subtask in self.subtasks:
            if subtask.checkbox.isChecked():
                completed += subtask.weight

        self.subtask_progress.setValue(int(completed))

    def DeleteSubtask(self, subtask):
        self.subtasks.remove(subtask)
        self.subtask_layout.removeWidget(subtask)
        subtask.deleteLater()
        self.UpdateSubtaskProgress()

    def EditSubtask(self, subtask):
        dialog = SubTaskDialog()
        dialog.name_input.setText(subtask.name.text())
        if dialog.exec():
            subtask.name.setText(dialog.name_input.text())

    def GetData(self):
        return {
            "name": self.name_label.text(),
            "duration": self.duration,
            "elapsed_seconds": self.elapsed_seconds,
            "timer_running": self.timer_running,
            "subtasks": [
                {
                    "name": subtask.name.text(),
                    "weight": subtask.weight,
                    "completed": subtask.checkbox.isChecked()
                }
                for subtask in self.subtasks
            ]
        }

    def AddSubtaskFromData(self,data):
        subtask = SubTaskWidget(
            data["name"],
            data["weight"]
        )

        subtask.checkbox.setChecked(
            data["completed"]
        )

        self.subtasks.append(subtask)

        subtask.completed_changed.connect(
            self.UpdateSubtaskProgress
        )

        subtask.deleted_request.connect(
            lambda: self.DeleteSubtask(subtask)
        )

        subtask.edit_requested.connect(
            lambda: self.EditSubtask(subtask)
        )

        self.subtask_layout.addWidget(subtask)
    
class TaskDialog(QDialog):
    def __init__(self):
        super().__init__()

        layout = QVBoxLayout()

        self.setWindowTitle("Nueva tarea")
        self.resize(300,200)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nombre de la tarea")
        

        self.time_input = QSpinBox()
        self.time_input.setRange(1,1440)
        self.time_input.setValue(30)

        self.button = QPushButton("Crear")

        layout.addWidget(QLabel("Nombre:"))
        layout.addWidget(self.name_input)

        layout.addWidget(QLabel("Duracion estimada (minutos):"))
        layout.addWidget(self.time_input)

        layout.addWidget(self.button)

        self.button.clicked.connect(self.accept)

        self.setLayout(layout)

class SubTaskWidget(QWidget):

    completed_changed = Signal()
    deleted_request = Signal()
    edit_requested = Signal()

    def __init__(self,name, weight):
        super().__init__()

        self.weight = weight

        layout = QHBoxLayout()
        self.setLayout(layout)

        self.checkbox = QCheckBox()
        self.name = QLabel(name)

        edit_button = QPushButton("Editar")
        edit_button.clicked.connect(self.edit_requested.emit )

        delete_button = QPushButton("Eliminar")
        delete_button.clicked.connect(self.deleted_request.emit)

        layout.addWidget(self.checkbox)
        layout.addWidget(self.name)
        layout.addStretch()
        layout.addWidget(edit_button)
        layout.addWidget(delete_button)
        

        self.checkbox.stateChanged.connect(lambda _: self.completed_changed.emit())

class SubTaskDialog(QDialog):
    def __init__(self,max_weight):
        super().__init__()

        layout = QVBoxLayout()

        self.setWindowTitle("Nueva subtarea")
        self.resize(300,200)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nombre de la subtarea")

        self.weight_input = QSpinBox()
        self.weight_input.setRange(1,max_weight)
        self.weight_input.setValue(10)
        self.weight_input.setSuffix("%")

        button = QPushButton("Crear")

        layout.addWidget(QLabel("Nombre:"))
        layout.addWidget(self.name_input)

        layout.addWidget(QLabel("Porcentaje:"))
        layout.addWidget(self.weight_input)

        layout.addWidget(button)
        layout.addStretch()

        button.clicked.connect(self.accept)

        self.setLayout(layout)


class ConfigDialog(QDialog):
    def __init__(self, config):
        super().__init__()

        self.config = config

        self.setWindowTitle("Configuracion")
        self.resize(300,250)

        layout = QVBoxLayout()


        self.worked_time_label = QLabel()
        self.UpdateWorkedTimeLabel()

        self.breaks_enabled = QCheckBox("Activar descansos")
        self.breaks_enabled.setChecked(True)

        self.short_break_every = QSpinBox()
        self.short_break_every.setRange(1, 1440)
        self.short_break_every.setValue(25)
        self.short_break_every.setSuffix(" minutos")

        self.short_break = QSpinBox()
        self.short_break.setRange(1,60)
        self.short_break.setValue(5)
        self.short_break.setSuffix(" minutos")

        self.long_break = QSpinBox()
        self.long_break.setRange(1,120)
        self.long_break.setValue(15)
        self.long_break.setSuffix(" minutos")

        self.long_break_every = QSpinBox()
        self.long_break_every.setRange(1,20)
        self.long_break_every.setValue(5)
        self.long_break_every.setSuffix(" descansos cortos")

        try:
            with open("config.json", "r", encoding="utf-8") as file:
                data = json.load(file)

            self.breaks_enabled.setChecked(data.get("breaks_enabled",True))
            self.short_break_every.setValue(data.get("short_break_every",25))
            self.short_break.setValue(data.get("short_break",5))
            self.long_break.setValue(data.get("long_break",15))
            self.long_break_every.setValue(data.get("long_break_every",4))
        except FileNotFoundError:
            pass

        save_button = QPushButton("Guardar")
        save_button.clicked.connect(self.SaveConfig)


        layout.addWidget(self.worked_time_label)

        layout.addWidget(self.breaks_enabled)

        layout.addWidget(QLabel("Descanso corto cada:"))
        layout.addWidget(self.short_break_every)

        layout.addWidget(QLabel("Descanso corto:"))
        layout.addWidget(self.short_break)

        layout.addWidget(QLabel("Descanso largo:"))
        layout.addWidget(self.long_break)

        layout.addWidget(QLabel("Descanso largo cada:"))
        layout.addWidget(self.long_break_every)

        layout.addWidget(save_button)

        self.setLayout(layout)

    def SaveConfig(self):
        data = {
            "breaks_enabled": self.breaks_enabled.isChecked(),
            "short_break_every": self.short_break_every.value(),
            "short_break": self.short_break.value(),
            "long_break": self.long_break.value(),
            "long_break_every": self.long_break_every.value()
        }

        with open("config.json", "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
        self.accept()

    def UpdateWorkedTimeLabel(self):
        seconds = self.config["worked_seconds_total"]

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60

        self.worked_time_label.setText(f"Tiempo trabajado total: {hours} h { minutes} min")

class BreakDialog(QDialog):
    def __init__(self, minutes, long_break, end_break, short_breaks_remaining):
        super().__init__()

        self.end_break = end_break
        self.remaining_seconds = minutes *60
        self.timer_running = True

        if long_break:
            self.setWindowTitle("Descanso largo")
            title = "Felicidades: has llegado al descanso largo vivo"
        else:
            self.setWindowTitle("Descanso")
            title = "Descanso"

        layout = QVBoxLayout()


        self.title_label = QLabel(title)

        self.title_label.setAlignment(Qt.AlignCenter)


        remaining_text = (f"Quedan {short_breaks_remaining} " f"descansos para el descanso largo")

        self.remaining_label = QLabel(remaining_text)


        self.timer_label = QLabel(self.FormatTime())
        self.timer_label.setAlignment(Qt.AlignCenter)

        self.pause_button = QPushButton("Pausar")
        self.pause_button.clicked.connect(self.TogglePause)

        self.skip_button = QPushButton("Saltar descanso")
        self.skip_button.clicked.connect(self.SkipBreak)


        layout.addWidget(self.title_label)
        if not long_break:
            layout.addWidget(self.remaining_label)
        layout.addWidget(self.timer_label)
        layout.addWidget(self.pause_button)
        layout.addWidget(self.skip_button)

        self.setLayout(layout)

        self.timer = QTimer()
        self.timer.timeout.connect(self.UpdateTimer)
        self.timer.start(1000)
        
    def FormatTime(self):
        minutes = self.remaining_seconds // 60
        seconds = self.remaining_seconds % 60

        return f"{minutes:02d}:{seconds:02d}"


    def UpdateTimer(self):
        if not self.timer_running:
            return

        self.remaining_seconds -= 1
        self.timer_label.setText(self.FormatTime())

        if self.remaining_seconds <= 0:
            self.EndBreak()


    def TogglePause(self):
        self.timer_running = not self.timer_running

        if self.timer_running:
            self.pause_button.setText("Pausar")
        else:
            self.pause_button.setText("Reanudar")


    def SkipBreak(self):
        self.EndBreak()


    def EndBreak(self):
        self.timer.stop()
        self.end_break()
        self.accept()

app = QApplication(sys.argv)

window = MainWindow()
window.show()

sys.exit(app.exec())