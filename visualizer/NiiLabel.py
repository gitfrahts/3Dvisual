class NiiLabel:
    def __init__(self, color, opacity, smoothness,name):
        self.actor = None
        self.property = None
        self.smoother = None
        self.color = color
        self.opacity = opacity
        self.smoothness = smoothness
        self.name = name