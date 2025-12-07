class VideoStream:
    def __init__(self, filename):
        self.filename = filename
        self.frameNum = 0
        self.frames = []
        
        # Parse the raw MJPEG file by identifying JPEG boundaries
        try:
            with open(filename, 'rb') as f:
                data = f.read()
                
            # JPEG Start of Image (SOI) marker: FF D8
            # JPEG End of Image (EOI) marker: FF D9
            
            start = 0
            while True:
                # Find next Start of Image
                start_pos = data.find(b'\xff\xd8', start)
                if start_pos == -1:
                    break
                
                # Find corresponding End of Image
                end_pos = data.find(b'\xff\xd9', start_pos)
                if end_pos == -1:
                    break
                    
                # Extract the frame (include the 2 bytes of EOI)
                frame = data[start_pos:end_pos+2]
                self.frames.append(frame)
                
                # Move start search to after this frame
                start = end_pos + 2
                
        except IOError:
            raise IOError(f"Could not open file: {filename}")

    def nextFrame(self):
        # Serve the next frame from our list
        if self.frameNum < len(self.frames):
            data = self.frames[self.frameNum]
            self.frameNum += 1
            return data
        return None
        
    def frameNbr(self):
        return self.frameNum