#include "WorkStations/FishScale.h"

#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/SeaCatch.h"

namespace FishScale
{
	// Where the parts sit on SM_FishScale (build_fish_station_g163.py)
	const FVector PanAt(0.0, 10.0, 74.0);
	const FVector NeedleAt(0.0, -22.95, 92.84);
	const FRotator DialLean(0.f, 0.f, -18.f); // its face looks along +Y and a little up
	constexpr float NeedleStart = -150.f;     // 0 kg; straight up is the middle of the dial, clockwise for who reads it
	const FVector FiguresAt(0.0, -21.95, 87.55); // on the dial, below the axis
	const FRotator FiguresTurn(18.f, 90.f, 0.f);
	constexpr float LookEvery = 0.2f;
	constexpr float SettledAfter = 0.6f; // the needle has to stand before the weight counts
	constexpr double PanFloor = 0.5;     // cm above the pan's origin
	/** The dial: kg, degrees from 0 kg on. build_fish_station_g163.py (MARKS) draws the same */
	const FVector2f Marks[] = { { 0.f, 0.f }, { 5.f, 180.f }, { 10.f, 210.f }, { 20.f, 245.f }, { 30.f, 270.f }, { 50.f, 300.f } };
}

AFishScale::AFishScale()
{
	bReplicates = true;
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	auto Part = [this](const TCHAR* Name, const TCHAR* Asset, USceneComponent* Parent)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		if (Parent)
		{
			C->SetupAttachment(Parent);
		}
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Fishing/Station/%s.%s"), Asset, Asset)).Object);
		return C;
	};
	Body = Part(TEXT("ScaleBody"), TEXT("SM_FishScale"), nullptr);
	SetRootComponent(Body);
	Body->SetCollisionProfileName(TEXT("BlockAll"));
	Pan = Part(TEXT("ScalePan"), TEXT("SM_FishScale_Pan"), Body);
	Pan->SetRelativeLocation(FishScale::PanAt);
	Pan->SetCollisionProfileName(TEXT("BlockAll"));
	Needle = Part(TEXT("ScaleNeedle"), TEXT("SM_FishScale_Needle"), Body);
	Needle->SetRelativeLocationAndRotation(FishScale::NeedleAt, (FishScale::DialLean.Quaternion() * FRotator(-FishScale::NeedleStart, 0.f, 0.f).Quaternion()).Rotator());
	Needle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Figures = CreateDefaultSubobject<UTextRenderComponent>(TEXT("ScaleFigures"));
	Figures->SetupAttachment(Body);
	Figures->SetRelativeLocationAndRotation(FishScale::FiguresAt, FishScale::FiguresTurn);
	Figures->SetHorizontalAlignment(EHTA_Center);
	Figures->SetVerticalAlignment(EVRTA_TextCenter);
	Figures->SetWorldSize(3.3f);
	Figures->SetTextRenderColor(FColor(28, 24, 20));
	Figures->SetText(FText::FromString(FRYSeaCatch::KgText(0.f)));
	PanRest = FishScale::PanAt;
}

void AFishScale::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFishScale, Kg);
}

void AFishScale::ServerWeigh()
{
	ACaveOddity* Piece = GetPiece();
	const float Sum = Piece ? Piece->GetKg() : 0.f;
	LyingFor = Piece && FMath::IsNearlyEqual(Sum, Kg, 0.01f) ? LyingFor + FishScale::LookEvery : 0.f;
	if (LyingFor >= FishScale::SettledAfter)
	{
		Piece->NoteWeighed();
		if (const ACH_Prisoner* By = LaidBy.Get())
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(By->GetController()))
			{
				bool bHeavy = false;
				const FString Line = FRYSeaCatch::WeightLine(Piece->GetGoods(), bHeavy);
				PC->Client_ShowStatusMessage(FText::FromString(Line.IsEmpty() ? TEXT("Tartı: ") + FRYSeaCatch::KgText(Sum) : Line + (bHeavy ? TEXT("   Ortalamadan ağır!") : TEXT(""))),
					bHeavy ? ENotifySeverity::Success : ENotifySeverity::Info);
			}
			LaidBy = nullptr;
		}
	}
	if (!FMath::IsNearlyEqual(Sum, Kg, 0.004f))
	{
		Kg = Sum;
		OnRep_Kg();
		ForceNetUpdate();
	}
}

void AFishScale::OnRep_Kg()
{
	bStill = false;
	Figures->SetText(FText::FromString(FRYSeaCatch::KgText(Kg)));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Pan->GetComponentLocation(), 0.45f, 0.7f);
}

void AFishScale::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && (LookTimer += DeltaSeconds) >= FishScale::LookEvery)
	{
		LookTimer = 0.f;
		ServerWeigh();
	}
	if (bStill || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const float Want = DegreesFor(Kg);
	const float Now = Swing.Update(Want, FMath::Min(DeltaSeconds, 0.05f), 1.6f, 0.28f);
	Needle->SetRelativeRotation(FishScale::DialLean.Quaternion() * FRotator(-(FishScale::NeedleStart + Now), 0.f, 0.f).Quaternion());
	Pan->SetRelativeLocation(PanRest - FVector(0.0, 0.0, FMath::Min(1.5, 0.006 * FMath::Max(0.f, Now)))); // its stem reaches 7 cm into the housing
	bStill = FMath::Abs(Now - Want) < 0.1f && FMath::Abs(Swing.Velocity) < 0.5f;
}

FText AFishScale::GetInteractPrompt_Implementation() const
{
	const ACaveOddity* Piece = GetPiece();
	// (with something in his hands the line is that of the thing he holds: "TARTIYA KOY")
	return Piece ? IInteractableInterface::Execute_GetInteractPrompt(Piece) : INVTEXT("TARTI BOŞ: balığı eline al, buraya koy");
}

ERYUse AFishScale::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	const ACaveOddity* Piece = GetPiece();
	return Piece ? IInteractableInterface::Execute_GetUseKind(Piece, Who, Hit) : ERYUse::Use;
}

void AFishScale::Interact_Implementation(AController* Interactor)
{
	// The piece itself asks who he is, how far away he stands and how often he does it
	if (ACaveOddity* Piece = HasAuthority() ? GetPiece() : nullptr)
	{
		IInteractableInterface::Execute_Interact(Piece, Interactor);
	}
}

float AFishScale::DegreesFor(float InKg)
{
	using namespace FishScale;
	const int32 Last = UE_ARRAY_COUNT(Marks) - 1;
	for (int32 i = 1; i <= Last; ++i)
	{
		if (InKg <= Marks[i].X)
		{
			return FMath::Lerp(Marks[i - 1].Y, Marks[i].Y, FMath::Max(0.f, InKg - Marks[i - 1].X) / (Marks[i].X - Marks[i - 1].X));
		}
	}
	return Marks[Last].Y + 8.f; // against its stop
}

ACaveOddity* AFishScale::GetPiece() const
{
	TArray<ACaveOddity*> On;
	ACaveOddity::GoodsOn(this, On);
	return On.Num() > 0 ? On[0] : nullptr;
}

bool AFishScale::LayOn(ACaveOddity* Piece, ACH_Prisoner* By)
{
	const ACaveOddity* There = GetPiece();
	if (!HasAuthority() || !IsValid(Piece) || (There && There != Piece))
	{
		return false;
	}
	// Along the tray, its middle over the middle of the pan; what is wider than the tray keeps off the dial behind it
	const FVector Half = Piece->GetHalfSize();
	Piece->StowAt(Pan, FTransform(FQuat::Identity, FVector(0.0, FMath::Max(0.0, Half.Y - 20.0), FishScale::PanFloor + Half.Z)));
	LaidBy = By;
	LyingFor = 0.f;
	LookTimer = 0.f;
	return true;
}

void AFishScale::PutBeside(ACaveOddity* Piece) const
{
	Piece->SetActorLocation(GetActorTransform().TransformPosition(FVector(0.0, 50.0 + Piece->GetHalfSize().Size2D(), 60.0)), false, nullptr, ETeleportType::TeleportPhysics);
	Piece->Spill(FVector::ZeroVector);
}
