import ConnectPlay.FourInRowModel

open ConnectPlay.FourInRowModel

def certificateText : String := include_str "../certificates/g4-v2.txt"

def main : IO Unit :=
  IO.println s!"certificate_check={checkClosureCertificate certificateText}"
