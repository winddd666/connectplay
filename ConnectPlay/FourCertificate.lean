import ConnectPlay.FourInRowModel

namespace ConnectPlay.FourCertificate

open FourInRowModel

def certificateText : String := include_str "../certificates/g4-v2.txt"

def parsed : ClosureCertificate :=
  (parseClosureCertificate certificateText).getD default

def choices : Choices := Std.HashMap.ofList parsed.choices

def whiteSet : WhiteSet := Std.HashMap.unitOfList parsed.whiteStates

def initialModel : ModelState :=
  { black := insert 0 (index 5 5), white := 0, outside := 0 }

theorem checks : checkClosureParsed parsed = true := by
  native_decide

end ConnectPlay.FourCertificate
