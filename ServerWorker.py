from random import randint
import sys, traceback, threading, socket
from VideoStream import VideoStream
from RtpPacket import RtpPacket

class ServerWorker:
    SETUP = 'SETUP'
    PLAY = 'PLAY'
    PAUSE = 'PAUSE'
    TEARDOWN = 'TEARDOWN'
    
    INIT = 0
    READY = 1
    PLAYING = 2
    state = INIT

    OK_200 = 0
    FILE_NOT_FOUND_404 = 1
    CON_ERR_500 = 2
    
    clientInfo = {}
    
    def __init__(self, clientInfo):
        self.clientInfo = clientInfo
        
    def run(self):
        threading.Thread(target=self.recvRtspRequest).start()
    
    def recvRtspRequest(self):
        connSocket = self.clientInfo['rtspSocket'][0]
        while True:            
            try:
                data = connSocket.recv(256)
                if data:
                    print("Data received:\n" + data.decode("utf-8"))
                    self.processRtspRequest(data.decode("utf-8"))
            except:
                break
    
    def processRtspRequest(self, data):
        request = data.split('\n')
        line1 = request[0].split(' ')
        requestType = line1[0]
        filename = line1[1]
        seq = request[1].split(' ')[1]
        
        if requestType == self.SETUP:
            if self.state == self.INIT:
                print("State: INIT -> READY")
                try:
                    self.clientInfo['videoStream'] = VideoStream(filename)
                    self.state = self.READY
                except IOError:
                    self.replyRtsp(self.FILE_NOT_FOUND_404, seq)
                
                self.clientInfo['session'] = randint(100000, 999999)
                self.replyRtsp(self.OK_200, seq)
                
                # Get the RTP port from the Setup request
                # Line looks like: Transport: RTP/UDP; client_port= 25000
                self.clientInfo['rtpPort'] = request[2].split(' ')[3]
        
        elif requestType == self.PLAY:
            if self.state == self.READY:
                print("State: READY -> PLAYING")
                self.state = self.PLAYING
                
                # Create the UDP socket for sending RTP data
                self.clientInfo['rtpSocket'] = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                
                # --- FIX FOR MACOS ERRNO 40 ---
                # Force the socket buffer to be large enough (1MB) to handle video frames
                self.clientInfo['rtpSocket'].setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1024*1024)
                # ------------------------------

                self.replyRtsp(self.OK_200, seq)
                
                # Create a new thread and event to handle RTP sending
                self.clientInfo['event'] = threading.Event()
                self.clientInfo['worker']= threading.Thread(target=self.sendRtp) 
                self.clientInfo['worker'].start()
        
        elif requestType == self.PAUSE:
            if self.state == self.PLAYING:
                print("State: PLAYING -> READY")
                self.state = self.READY
                self.clientInfo['event'].set()
                self.replyRtsp(self.OK_200, seq)
        
        elif requestType == self.TEARDOWN:
            print("State: TEARDOWN")
            self.clientInfo['event'].set()
            self.replyRtsp(self.OK_200, seq)
            # Close the RTP socket
            if 'rtpSocket' in self.clientInfo:
                self.clientInfo['rtpSocket'].close()
            
    def sendRtp(self):
        """Send RTP packets over UDP."""
        while True:
            self.clientInfo['event'].wait(0.05) 
            
            # Stop sending if pause or teardown
            if self.clientInfo['event'].isSet(): 
                break 
                
            data = self.clientInfo['videoStream'].nextFrame()
            
            if data: 
                frameNumber = self.clientInfo['videoStream'].frameNbr()
                try:
                    address = self.clientInfo['rtspSocket'][1][0]
                    port = int(self.clientInfo['rtpPort'])
                    packet = RtpPacket()
                    packet.encode(2, 0, 0, 0, frameNumber, 0, 26, 0, data)
                    
                    self.clientInfo['rtpSocket'].sendto(packet.getPacket(), (address, port))
                except:
                    print("Connection Error")
                    traceback.print_exc()

    def replyRtsp(self, code, seq):
        if code == self.OK_200:
            #print("200 OK")
            reply = 'RTSP/1.0 200 OK\nCSeq: ' + seq + '\nSession: ' + str(self.clientInfo['session'])
            connSocket = self.clientInfo['rtspSocket'][0]
            connSocket.send(reply.encode())
        
        elif code == self.FILE_NOT_FOUND_404:
            print("404 NOT FOUND")
        elif code == self.CON_ERR_500:
            print("500 CONNECTION ERROR")