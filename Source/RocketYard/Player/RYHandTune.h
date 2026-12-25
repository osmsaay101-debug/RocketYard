// G-167, only while the poses are being worked out: ry.HandTune <name> <x>[,<y>,<z>] tries another number without a build. Goes away again.
#pragma once

#include "CoreMinimal.h"

namespace RYTune
{
	double T(const TCHAR* Name, double Default);
	FVector TV(const TCHAR* Name, const FVector& Default);
}
#define RYT(Name, Default) RYTune::T(TEXT(Name), Default)
#define RYV(Name, ...) RYTune::TV(TEXT(Name), FVector(__VA_ARGS__))
