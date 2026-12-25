#include "WorkStations/FishBellyView.h"

#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYTrade.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "Widgets/Images/SImage.h"
#include "WorkStations/FishSurgeryRules.h"
#include "WorkStations/SeaCatch.h"

namespace FishBelly
{
	constexpr int32 NumDashes = 26;
	constexpr float EyeUp = 32.f, EyeBack = 8.f; // units: above the belly and towards himself
	constexpr float NearestEye = 24.f;           // cm
	constexpr float GooSeconds = 3.2f;
	constexpr float ScalpelUnits = 15.f;

	const TCHAR* const OrganNames[RYSurgery::NumOrgans] = { TEXT("Liver"), TEXT("Heart"), TEXT("Gut"), TEXT("Stomach"), TEXT("Bladder"), TEXT("Roe"), TEXT("Kidney"), TEXT("Gall") };

	UStaticMesh* Load(const TCHAR* Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Art/Fishing/Station/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
	UStaticMesh* Shape(const TCHAR* Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Name, Name));
	}

	FRYBurstParams Drops(const FLinearColor& Color, float Unit, int32 Count)
	{
		FRYBurstParams P = FRYBurstParams::Chips(Color, Count);
		P.bSpheres = true;
		P.SizeCm = 0.35f * Unit;
		P.Speed = 45.f * FMath::Sqrt(Unit);
		P.Gravity = 420.f;
		P.Life = 0.5f;
		return P;
	}
	const FLinearColor Blood(0.32f, 0.025f, 0.03f), Gall(0.16f, 0.42f, 0.03f);
}

AFishBellyView::AFishBellyView()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
	WorkLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("WorkLight"));
	WorkLight->SetupAttachment(RootComponent);
	WorkLight->SetIntensityUnits(ELightUnits::Lumens);
	WorkLight->SetLightColor(FLinearColor(1.f, 0.9f, 0.76f));
	WorkLight->SetCastShadows(false);
}

void AFishBellyView::EndPlay(const EEndPlayReason::Type Reason)
{
	HideGoo();
	Super::EndPlay(Reason);
}

UStaticMeshComponent* AFishBellyView::Part(UStaticMesh* Mesh)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetupAttachment(RootComponent);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->RegisterComponent();
	Parts.Add(C);
	return C;
}

void AFishBellyView::Sound(ERYProcSfx Sfx, float Volume, float Pitch) const
{
	URYTactileFX::Sound(this, nullptr, Sfx, Spot.Work.GetLocation(), Volume, Pitch);
}

double AFishBellyView::BellyAt(double X) const
{
	const TArray<FVector2D>& H = Spot.Height;
	if (H.IsEmpty())
	{
		return 0.0;
	}
	for (int32 i = 1; i < H.Num(); ++i)
	{
		if (X <= H[i].X)
		{
			return FMath::Lerp(H[i - 1].Y, H[i].Y, FMath::Clamp((X - H[i - 1].X) / FMath::Max(0.01, H[i].X - H[i - 1].X), 0.0, 1.0));
		}
	}
	return H.Last().Y;
}

void AFishBellyView::Begin(const FFishBellySpot& InSpot)
{
	Spot = InSpot;
	SetActorTransform(FTransform(Spot.Work.GetRotation(), Spot.Work.GetLocation()));
	const float Eye = FMath::Max(FishBelly::NearestEye, FishBelly::EyeUp * Spot.Unit);
	WorkLight->SetWorldLocation(World(-9.0, 9.0 * Spot.Side, 0.0) + Spot.Work.GetUnitAxis(EAxis::Z) * Eye * 0.8);
	WorkLight->SetIntensity(9.f * FMath::Square(Eye / 30.f));
	WorkLight->SetAttenuationRadius(Eye * 3.f);

	UStaticMesh* Cube = FishBelly::Shape(TEXT("Cube"));
	UStaticMesh* Ball = FishBelly::Shape(TEXT("Sphere"));
	for (int32 i = 0; i < FishBelly::NumDashes; ++i)
	{
		UStaticMeshComponent* Dash = Part(Cube);
		URYTactileFX::Paint(Dash, FLinearColor(0.05f, 0.02f, 0.02f));
		Dash->SetCastShadow(false);
		Dashes.Add(Dash);
		UStaticMeshComponent* Cut = Part(Ball);
		URYTactileFX::Paint(Cut, FishBelly::Blood);
		Cut->SetCastShadow(false);
		Cut->SetVisibility(false);
		Slit.Add(Cut);
	}
	Scalpel = Part(FishBelly::Load(TEXT("SM_Tool_Scalpel")));
	GooTexture = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Junk/T_View_Goo.T_View_Goo"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Blade.Value = World(RYSurgery::CutFrom, 0.0, 6.0);
}

void AFishBellyView::GetView(FVector& OutLocation, FRotator& OutRotation, float& OutFov) const
{
	const float Eye = FMath::Max(FishBelly::NearestEye, FishBelly::EyeUp * Spot.Unit);
	const FVector Up = Spot.Work.GetUnitAxis(EAxis::Z), Towards = Spot.Work.GetUnitAxis(EAxis::Y) * Spot.Side;
	OutLocation = Spot.Work.GetLocation() + Up * Eye + Towards * Eye * (FishBelly::EyeBack / FishBelly::EyeUp);
	OutRotation = FRotationMatrix::MakeFromXZ(Spot.Work.GetLocation() - OutLocation, -Towards).Rotator();
	OutFov = Fov;
}

void AFishBellyView::Fit(FPiece& Piece, const FVector& Units) const
{
	const FBox Box = Piece.Mesh->GetStaticMesh() ? Piece.Mesh->GetStaticMesh()->GetBoundingBox() : FBox(FVector(-50.0), FVector(50.0));
	const FVector Size = Box.GetSize().ComponentMax(FVector(0.01));
	Piece.Scale = Units * Spot.Unit / Size;
	Piece.Middle = Box.GetCenter() * Piece.Scale;
}

void AFishBellyView::MakeInside(const RYSurgery::FLogic& Fish)
{
	bInside = true;
	for (const RYSurgery::FOrgan& O : Fish.Organs)
	{
		FPiece& Piece = Organs.AddDefaulted_GetRef();
		UStaticMesh* Mesh = FishBelly::Load(*FString::Printf(TEXT("SM_Organ_%s"), FishBelly::OrganNames[O.Kind]));
		Piece.Mesh = Part(Mesh ? Mesh : FishBelly::Shape(TEXT("Sphere")));
		if (!Mesh)
		{
			URYTactileFX::Paint(Piece.Mesh, O.Kind == RYSurgery::Gall ? FishBelly::Gall : FishBelly::Blood);
		}
		Fit(Piece, FVector(O.RX * 2.15, O.RY * 2.15, FMath::Min(O.RX, O.RY) * 1.3));
		Piece.At.Value = FVector(O.X, O.Y, -Spot.Depth);
	}
	for (const RYSurgery::FGem& G : Fish.Gems)
	{
		FPiece& Piece = Gems.AddDefaulted_GetRef();
		const TArray<FName>& Ids = FRYSeaCatch::GemIds();
		const FRYTradeGoodsRow* Goods = Ids.IsValidIndex(G.Kind) ? FRYTrade::FindGoods(Ids[G.Kind]) : nullptr;
		UStaticMesh* Mesh = Goods && Goods->Models.Num() > 0 ? Goods->Models[0].LoadSynchronous() : nullptr;
		Piece.Mesh = Part(Mesh ? Mesh : FishBelly::Shape(TEXT("Sphere")));
		const FVector Size = Piece.Mesh->GetStaticMesh()->GetBoundingBox().GetSize();
		Fit(Piece, Size * (2.3 / FMath::Max(0.01, Size.GetMax())));
	}
}

void AFishBellyView::Show(const RYSurgery::FLogic& Fish, const FVector2D& Hand, bool bPressing, float DeltaSeconds)
{
	const float Dt = FMath::Min(DeltaSeconds, 1.f / 20.f);
	const float Unit = Spot.Unit;
	Clock += Dt;
	if (Fish.IsFrozen())
	{
		return;
	}

	// ---- the line and the slit
	const double Piece = (RYSurgery::CutTo - RYSurgery::CutFrom) / FishBelly::NumDashes;
	for (int32 i = 0; i < Dashes.Num(); ++i)
	{
		const double X = RYSurgery::CutFrom + (i + 0.5) * Piece;
		const bool bCut = Fish.Cut > X;
		const double Y = Fish.Line(X), Tilt = (Fish.Line(X + 0.2) - Fish.Line(X - 0.2)) / 0.4;
		const FRotator Turn(FMath::RadiansToDegrees(FMath::Atan2(BellyAt(X + 0.4) - BellyAt(X - 0.4), 0.8)), FMath::RadiansToDegrees(FMath::Atan(Tilt)), 0.f);
		const FVector At = FVector(X, Y, BellyAt(X)) * Unit;
		Dashes[i]->SetVisibility(!bCut && !Fish.bOpen && i % 2 == 0);
		Dashes[i]->SetRelativeTransform(FTransform(Turn, At, FVector(Piece * 0.9, 0.17, 0.12) * Unit * 0.01));
		// The slit gapes more the longer it is behind the blade
		const double Wide = 0.28 + 0.6 * FMath::Clamp((Fish.Cut - X) / 6.0, 0.0, 1.0);
		Slit[i]->SetVisibility(bCut && !Fish.bOpen);
		Slit[i]->SetRelativeTransform(FTransform(Turn, At, FVector(Piece * 2.1, Wide, 0.3) * Unit * 0.01));
	}

	// ---- the blade: over the hand, down on the belly while he cuts; it lies aside once the belly is open
	const bool bBlade = !Fish.bOpen;
	Scalpel->SetVisibility(bBlade);
	if (bBlade)
	{
		const double X = Fish.bCutting ? FMath::Min(Hand.X, Fish.Cut + 0.4) : Hand.X;
		const double Lift = Fish.bCutting ? 0.0 : bPressing ? 0.5 : 1.6;
		const FVector To = World(X, Fish.bCutting ? Fish.Line(X) * 0.5 + Hand.Y * 0.5 : Hand.Y, BellyAt(X) + Lift);
		const FVector At = Blade.Update(To, Dt, 12.f, 0.9f);
		const float Kick = BladeSlip.Update(0.f, Dt, 5.f, 0.35f);
		const FVector Towards = Spot.Work.GetUnitAxis(EAxis::Y) * Spot.Side, Right = Spot.Work.GetUnitAxis(EAxis::X) * Spot.Side;
		// The handle leans back towards his right hand
		const FVector Handle = (Spot.Work.GetUnitAxis(EAxis::Z) * 0.75 + Towards * 0.5 + Right * 0.55).GetSafeNormal().RotateAngleAxis(Kick, Towards);
		const FBox Box = Scalpel->GetStaticMesh() ? Scalpel->GetStaticMesh()->GetBoundingBox() : FBox(FVector(-7.0), FVector(7.0));
		// Its model: the point of the blade at the origin, the handle along +Z, it cuts towards +X
		Scalpel->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZX(Handle, Spot.Work.GetUnitAxis(EAxis::X)).ToQuat(), At, FVector(FishBelly::ScalpelUnits * Unit / FMath::Max(1.0, Box.GetSize().GetMax()))));
		if (Fish.bCutting && (SawTimer -= Dt) <= 0.f)
		{
			SawTimer = 0.11f;
			Sound(ERYProcSfx::Rustle, 0.3f, FMath::FRandRange(1.5f, 1.8f));
		}
		return;
	}
	if (!bInside)
	{
		MakeInside(Fish);
	}

	// ---- what lies inside
	const FQuat Base = Spot.Work.GetRotation();
	const int32 Num = Organs.Num();
	for (int32 i = 0; i < Num; ++i)
	{
		FPiece& P = Organs[i];
		const RYSurgery::FOrgan& O = Fish.Organs[i];
		const bool bHeld = Fish.Held == i;
		if (P.Gone > 0.f)
		{
			continue;
		}
		const float Squash = P.Squash.Update(0.f, Dt, 5.f, 0.25f);
		if (O.bOut && !bHeld && !P.bLoose)
		{
			P.bLoose = true;
			P.Fall = FVector(O.X * 0.8, (O.Y >= 0 ? 1.0 : -1.0) * 9.0, 10.0);
			P.Spin = FMath::FRandRange(-200.f, 200.f);
		}
		FVector At;
		if (P.bLoose)
		{
			At = P.At.Value;
			if (!P.bLanded)
			{
				P.Fall.Z -= 90.0 * Dt;
				At += P.Fall * Dt;
				P.Turned += P.Spin * Dt;
				if (At.Z <= Spot.Ground + O.RY * 0.5)
				{
					At.Z = Spot.Ground + O.RY * 0.5;
					P.bLanded = true;
					P.Squash.Kick(-7.f);
					Sound(ERYProcSfx::Splash, 0.35f, FMath::FRandRange(0.6f, 0.8f));
				}
				P.At.Value = At;
			}
		}
		else
		{
			int32 Below = 0, All = 0;
			for (const RYSurgery::FOrgan& Other : Fish.Organs)
			{
				All += Other.bOut ? 0 : 1;
				Below += !Other.bOut && Other.Layer < O.Layer ? 1 : 0;
			}
			// G-166: pushed aside it lies on the edge of the belly and not in the flesh
			const double Aside = FMath::Clamp((FMath::Abs(O.Y) - Fish.HalfWidth * 0.55) / (Fish.HalfWidth * 0.5), 0.0, 1.0);
			const double Rest = FMath::Lerp(-Spot.Depth * (0.62 - 0.5 * Below / FMath::Max(1, All)), 0.7, Aside);
			const FVector To = bHeld ? FVector(FMath::Clamp(Hand.X + (O.X - Fish.HX), -17.0, 17.0), Hand.Y + (O.Y - Fish.HY), 1.6) : FVector(O.X, O.Y, Rest);
			const FVector Before = P.At.Value;
			At = P.At.Update(To, Dt, bHeld ? 7.f : 5.f, 0.45f);
			P.Squash.Kick(static_cast<float>((At - Before).Size()) * 0.12f);
		}
		// The heart still beats, everything else breathes a little
		const float Beat = O.Kind == RYSurgery::Heart ? 0.09f * FMath::Pow(FMath::Max(0.f, FMath::Sin(Clock * 7.f)), 6.f) : 0.012f * FMath::Sin(Clock * 2.f + i);
		const FVector Scale = P.Scale * FVector(1.f + Squash * 0.5f + Beat, 1.f - Squash * 0.35f + Beat, 1.f - Squash * 0.35f + Beat);
		const FQuat Turn = Base * FQuat(FVector::UpVector, O.Turn + FMath::DegreesToRadians(P.Turned));
		P.Mesh->SetWorldTransform(FTransform(Turn, World(At.X, At.Y, At.Z) - Turn.RotateVector(P.Middle), Scale));
	}
	for (int32 i = 0; i < Gems.Num(); ++i)
	{
		FPiece& P = Gems[i];
		const RYSurgery::FGem& G = Fish.Gems[i];
		if (!G.IsThere())
		{
			// Up to his eye and into the bag; one that the gall has got just goes
			P.Gone += Dt / (G.bTaken ? 0.45f : 0.2f);
			P.Mesh->SetVisibility(P.Gone < 1.f);
		}
		const bool bBare = Fish.bOpen && G.IsThere() && Fish.IsBare(G);
		if (bBare && !P.bShown)
		{
			P.bShown = true;
			P.Squash.Kick(9.f);
			Sound(ERYProcSfx::Click, 0.6f, 2.4f);
		}
		const float Pop = P.Squash.Update(0.f, Dt, 4.f, 0.2f);
		const float Up = FMath::Clamp(P.Gone, 0.f, 1.f);
		const FQuat Turn = Base * FQuat(FVector::UpVector, G.Turn + (bBare ? 0.35f * FMath::Sin(Clock * 1.7f + i) : 0.f) + Up * 5.f);
		const FVector Scale = P.Scale * (1.f + Pop * 0.35f) * (G.bLost ? 1.f - Up : 1.f);
		const double Bottom = -Spot.Depth * 0.72 + 0.9 + (G.bTaken ? Up * Up * 26.0 : 0.0);
		P.Mesh->SetWorldTransform(FTransform(Turn, World(G.X * (1.f - Up), G.Y * (1.f - Up), Bottom) - Turn.RotateVector(P.Middle), Scale));
	}
	if (Goo && FPlatformTime::Seconds() - GooSince > FishBelly::GooSeconds)
	{
		HideGoo();
	}
}

void AFishBellyView::React(ACH_Prisoner* Who, const FRYTaskEvent& Event, const RYSurgery::FLogic& Fish)
{
	const FVector Up = Spot.Work.GetUnitAxis(EAxis::Z);
	const int32 Index = static_cast<int32>(Event.A);
	const FVector There = Fish.Organs.size() > 0 && Event.Id >= RYSurgery::EvGrab && Event.Id != RYSurgery::EvGem && Event.Id != RYSurgery::EvDone
		? World(Fish.Organs[FMath::Clamp(Index, 0, static_cast<int32>(Fish.Organs.size()) - 1)].X, Fish.Organs[FMath::Clamp(Index, 0, static_cast<int32>(Fish.Organs.size()) - 1)].Y, 0.0)
		: World(Fish.Cut, Fish.Line(Fish.Cut), BellyAt(Fish.Cut));
	switch (Event.Id)
	{
	case RYSurgery::EvBegun:
		Sound(ERYProcSfx::Rustle, 0.6f, 0.8f);
		URYTactileFX::Burst(this, There, Up, FishBelly::Drops(FishBelly::Blood, Spot.Unit, 5));
		break;
	case RYSurgery::EvSlip:
		BladeSlip.Kick(500.f);
		Sound(ERYProcSfx::Squeak, 0.5f, 0.7f);
		URYTactileFX::CameraKick(Who, FVector(-0.4f, 0.2f, 0.f), FRotator(0.f, 0.f, 0.6f));
		break;
	case RYSurgery::EvOpen:
		Sound(ERYProcSfx::Splash, 0.7f, 0.6f);
		Sound(ERYProcSfx::Hiss, 0.35f, 0.7f); // that has been in there for a while
		URYTactileFX::Burst(this, World(0.0, 0.0, 0.0), Up, FishBelly::Drops(FishBelly::Blood, Spot.Unit, 12));
		break;
	case RYSurgery::EvGrab:
		if (Organs.IsValidIndex(Index))
		{
			Organs[Index].Squash.Kick(5.f);
			Sound(Fish.Organs[Index].Kind == RYSurgery::Bladder ? ERYProcSfx::Squeak : ERYProcSfx::Splash, 0.35f, Fish.Organs[Index].Kind == RYSurgery::Bladder ? 1.3f : 1.5f);
		}
		break;
	case RYSurgery::EvOut:
		if (Organs.IsValidIndex(Index))
		{
			Organs[Index].Squash.Kick(9.f);
			Sound(ERYProcSfx::Click, 0.6f, 0.5f); // plop
			URYTactileFX::Burst(this, There, Up, FishBelly::Drops(FishBelly::Blood, Spot.Unit, 5));
		}
		break;
	case RYSurgery::EvGem:
		Sound(ERYProcSfx::Click, 0.9f, 1.5f);
		Sound(ERYProcSfx::Click, 0.7f, 2.2f);
		break;
	case RYSurgery::EvBurst:
		if (Organs.IsValidIndex(Index))
		{
			Organs[Index].Gone = 1.f;
			Organs[Index].Mesh->SetVisibility(false);
		}
		Sound(ERYProcSfx::Splash, 1.f, 0.7f);
		Sound(ERYProcSfx::Squeak, 0.7f, 0.6f);
		URYTactileFX::Burst(this, There, Up, FishBelly::Drops(FishBelly::Gall, Spot.Unit, 22));
		URYTactileFX::CameraKick(Who, FVector(-1.f, 0.f, 0.3f), FRotator(0.8f, 0.f, -1.f));
		ShowGoo();
		break;
	default:
		break;
	}
}

void AFishBellyView::ShowGoo()
{
	GooSince = FPlatformTime::Seconds();
	if (Goo || !GooTexture || !GetWorld() || !GetWorld()->GetGameViewport())
	{
		return;
	}
	GooBrush.SetResourceObject(GooTexture);
	GooBrush.DrawAs = ESlateBrushDrawType::Image;
	const TWeakObjectPtr<AFishBellyView> Weak(this);
	Goo = SNew(SImage).Image(&GooBrush).Visibility(EVisibility::HitTestInvisible).ColorAndOpacity_Lambda([Weak]()
	{
		// Wiped off with the sleeve: it is there at once and goes slowly
		const double Age = Weak.IsValid() ? FPlatformTime::Seconds() - Weak->GooSince : 99.0;
		return FSlateColor(FLinearColor(1.f, 1.f, 1.f, static_cast<float>(1.0 - FMath::Clamp((Age - 1.2) / (FishBelly::GooSeconds - 1.2), 0.0, 1.0))));
	});
	GetWorld()->GetGameViewport()->AddViewportWidgetContent(Goo.ToSharedRef(), 5);
}

void AFishBellyView::HideGoo()
{
	if (Goo && GetWorld() && GetWorld()->GetGameViewport())
	{
		GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Goo.ToSharedRef());
	}
	Goo.Reset();
}
