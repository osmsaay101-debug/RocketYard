#include "UI/WBP_NameTags.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionQueryParams.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/COMP_ProximityVoice.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileStation.h"
#include "UI/NameTagRules.h"
#include "UI/RocketYardUIBuilder.h"
#include "WorkStations/FarmCropPlot.h"

namespace
{
	const FName HeadBone(TEXT("Head"));

	// the sound wave: three bars beside the name. The same room is left free on the other side, so the name stays over his head
	constexpr int32 WaveBars = 3;
	constexpr float WaveWide = 3.f, WaveHigh = 13.f, WaveGap = 2.f, WaveAway = 6.f;
	constexpr float WaveRoom = WaveAway + WaveBars * (WaveWide + WaveGap);

	/** Where his head really is: heads and heights are not the same for everybody */
	FTransform HeadOf(const ACH_Prisoner& Who)
	{
		const USkeletalMeshComponent* Body = Who.GetMesh();
		return Body && Body->DoesSocketExist(HeadBone) ? Body->GetSocketTransform(HeadBone)
			: FTransform(Who.GetActorLocation() + FVector(0.f, 0.f, Who.GetSimpleCollisionHalfHeight() - 25.f));
	}

	/** How much bigger than modelled his head is. The bones carry the 100 of their file, so it is measured against the rest pose */
	float HeadSize(const ACH_Prisoner& Who, const FTransform& Head)
	{
		const USkeletalMesh* Mesh = Who.GetMesh() ? Who.GetMesh()->GetSkeletalMeshAsset() : nullptr;
		if (!Mesh)
		{
			return 1.f;
		}
		const FReferenceSkeleton& Bones = Mesh->GetRefSkeleton();
		double Rest = 1.0;
		for (int32 Bone = Bones.FindBoneIndex(HeadBone); Bone != INDEX_NONE; Bone = Bones.GetParentIndex(Bone))
		{
			Rest *= FMath::Abs(Bones.GetRefBonePose()[Bone].GetScale3D().Z);
		}
		return FMath::Clamp(FMath::Abs(Head.GetScale3D().Z) / FMath::Max(Rest, UE_KINDA_SMALL_NUMBER), 0.5, 2.0);
	}
}

TSharedRef<SWidget> UWBP_NameTags::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		SetVisibility(ESlateVisibility::HitTestInvisible);
		Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("NameTagsRoot"));
		WidgetTree->RootWidget = Canvas;
	}
	return Super::RebuildWidget();
}

const FRYNameTag* UWBP_NameTags::Find(const ACH_Prisoner* Who) const
{
	return Who ? Tags.FindByPredicate([Who](const FRYNameTag& Tag) { return Tag.Who.Get() == Who; }) : nullptr;
}

float UWBP_NameTags::GetNameAlpha(const ACH_Prisoner* Who) const
{
	const FRYNameTag* Tag = Find(Who);
	return Tag ? Tag->Alpha : 0.f;
}

bool UWBP_NameTags::ShowsSpeaking(const ACH_Prisoner* Who) const
{
	const FRYNameTag* Tag = Find(Who);
	return Tag && Tag->bSpeaks && Tag->Alpha > 0.f;
}

FRYNameTag& UWBP_NameTags::TagFor(ACH_Prisoner* Who)
{
	if (const FRYNameTag* Mine = Find(Who))
	{
		return const_cast<FRYNameTag&>(*Mine);
	}
	for (FRYNameTag& Tag : Tags)
	{
		if (!Tag.Who.IsValid()) // somebody who has left, or his old body
		{
			Tag.Who = Who;
			Tag.Alpha = 0.f;
			return Tag;
		}
	}

	using B = FRocketYardUIBuilder;
	const int32 i = Tags.Num();
	auto Named = [i](const TCHAR* Part) { return FName(*FString::Printf(TEXT("NameTag%d_%s"), i, Part)); };
	FRYNameTag& Tag = Tags.AddDefaulted_GetRef();
	Tag.Who = Who;
	Tag.Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Named(TEXT("Row")));
	Tag.Row->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Tag.Row))
	{
		S->SetAutoSize(true);
		S->SetAlignment(FVector2D(0.5f, 1.f)); // its foot stands where the row is moved to
	}

	USpacer* Even = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), Named(TEXT("Even")));
	Even->SetSize(FVector2D(WaveRoom, 1.f));
	Tag.Row->AddChildToHorizontalBox(Even);

	Tag.Name = B::MakeHeading(WidgetTree, Named(TEXT("Name")), FString(), FNameTagRulesRow::Get().FontSize, RYStyle::TextMain);
	FSlateFontInfo Font = Tag.Name->GetFont();
	Font.OutlineSettings = FFontOutlineSettings(1, FLinearColor(0.f, 0.f, 0.f, 0.55f)); // to be read against the sky and in the dark
	Tag.Name->SetFont(Font);
	Tag.Row->AddChildToHorizontalBox(Tag.Name);

	for (int32 Bar = 0; Bar < WaveBars; ++Bar)
	{
		UImage* Line = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Named(*FString::Printf(TEXT("Wave%d"), Bar)));
		FSlateBrush Brush = B::MakeRoundedBrush(RYStyle::Good, FLinearColor(0.f, 0.f, 0.f, 0.55f), WaveWide * 0.5f, 0.5f);
		Brush.ImageSize = FVector2D(WaveWide, WaveHigh);
		Line->SetBrush(Brush);
		Line->SetRenderOpacity(0.f);
		if (UHorizontalBoxSlot* S = Tag.Row->AddChildToHorizontalBox(Line))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(Bar == 0 ? WaveAway : 0.f, 0.f, WaveGap, 0.f));
		}
		Tag.Wave.Add(Line);
	}
	return Tag;
}

bool UWBP_NameTags::CanSee(const FVector& Eye, const ACH_Prisoner& Who, const TArray<const AActor*>& People) const
{
	if (Who.IsHidden() || Who.IsAdminSpectating())
	{
		return false;
	}
	// The bones of a body that nobody draws stand still: behind a low wall he may have ducked while his head bone is still up there
	FVector Head = HeadOf(Who).GetLocation();
	Head.Z = FMath::Min(Head.Z, Who.GetActorLocation().Z + Who.GetSimpleCollisionHalfHeight());
	if (FVector::DistSquared(Eye, Head) > FMath::Square(FNameTagRulesRow::Get().GoneAt)
		|| UCOMP_PrisonerWatch::IsCoveredFrom(&Who, Eye)) // G-155: hidden from the guards in the corn is hidden from us
	{
		return false;
	}

	// against the real shape of things: one looks through the bars of a cell, not through its wall
	FCollisionQueryParams Params(SCENE_QUERY_STAT(NameTagSight), true);
	Params.AddIgnoredActors(People);
	for (int32 Plants = 0; Plants < 24; ++Plants)
	{
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, Head, ECC_Visibility, Params))
		{
			return true;
		}
		if (!ADenseCornfieldManager::IsSeeThrough(Hit.GetActor())) // G-159: the balls round the cobs are there for the use key
		{
			return false;
		}
		Params.AddIgnoredActor(Hit.GetActor());
	}
	return false;
}

void UWBP_NameTags::LookRound(const ACH_Prisoner* Me, const FVector& Eye)
{
	for (FRYNameTag& Tag : Tags)
	{
		Tag.bSeen = false;
	}
	const AGameStateBase* State = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	if (!Me || !State)
	{
		return;
	}

	// People do not hide each other's names, nor does what they carry, nor what I sit in
	TArray<ACH_Prisoner*> Others;
	TArray<const AActor*> People;
	TArray<AActor*> With;
	for (const APlayerState* PS : State->PlayerArray)
	{
		if (ACH_Prisoner* Who = PS ? Cast<ACH_Prisoner>(PS->GetPawn()) : nullptr)
		{
			People.Add(Who);
			Who->GetAttachedActors(With, true, true);
			People.Append(With);
			if (Who != Me)
			{
				Others.Add(Who);
			}
		}
	}
	if (const AActor* Seat = Me->GetAttachParentActor())
	{
		People.Add(Seat);
	}

	for (ACH_Prisoner* Who : Others)
	{
		const APlayerState* PS = Who->GetPlayerState();
		if (!PS || !CanSee(Eye, *Who, People))
		{
			continue;
		}
		FRYNameTag& Tag = TagFor(Who);
		Tag.bSeen = true;
		Tag.bSpeaks = Who->GetVoiceComponent() && Who->GetVoiceComponent()->IsTalkingNow();
		Texts.Set(Tag.Name, FNameTagRulesRow::Get().Fit(PS->GetPlayerName()));
	}
}

void UWBP_NameTags::Place(FRYNameTag& Tag, const FVector& Eye, const FVector2D& Screen, float Dt)
{
	const FNameTagRulesRow& Rules = FNameTagRulesRow::Get();
	const APlayerController* PC = GetOwningPlayer();
	const ACH_Prisoner* Who = Tag.Who.Get();
	int32 X = 0, Y = 0;
	PC->GetViewportSize(X, Y);
	if (!Who || !Who->GetMesh() || X <= 0 || Y <= 0 || (!Tag.bSeen && Tag.Alpha <= 0.f))
	{
		Tag.Alpha = 0.f;
		Tag.Row->SetVisibility(ESlateVisibility::Collapsed);
		return;
	}

	const FTransform Head = HeadOf(*Who);
	const FVector Feet = Who->GetMesh()->GetComponentLocation(); // smooth on every machine, the capsule jumps with the network
	const FVector Up = Head.GetLocation() + FVector(0.f, 0.f, Rules.AboveHead * HeadSize(*Who, Head)) - Feet;
	Tag.Up = Tag.Alpha > 0.f ? FMath::VInterpTo(Tag.Up, Up, Dt, 10.f) : Up;
	Tag.Alpha = Rules.Step(Tag.Alpha, Tag.bSeen ? Rules.FadeAt(FVector::Dist(Eye, Head.GetLocation())) : 0.f, Dt);

	FVector2D Pixel = FVector2D::ZeroVector;
	const bool bShow = Tag.Alpha > 0.f && PC->ProjectWorldLocationToScreen(Feet + Tag.Up, Pixel, true);
	Tag.Row->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	if (!bShow)
	{
		return;
	}
	Tag.Row->SetRenderTranslation(FVector2D(FMath::RoundToDouble(Pixel.X) / X * Screen.X, FMath::RoundToDouble(Pixel.Y) / Y * Screen.Y));
	Tag.Row->SetRenderOpacity(Tag.Alpha);
	for (int32 Bar = 0; Bar < Tag.Wave.Num(); ++Bar)
	{
		Tag.Wave[Bar]->SetRenderOpacity(Tag.bSpeaks ? 1.f : 0.f);
		if (Tag.bSpeaks)
		{
			Tag.Wave[Bar]->SetRenderScale(FVector2D(1.f, 0.35f + 0.65f * FMath::Abs(FMath::Sin(Clock * (7.f + Bar) + Bar * 1.9f))));
		}
	}
}

void UWBP_NameTags::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	const APlayerController* PC = GetOwningPlayer();
	if (!Canvas || !PC || !PC->PlayerCameraManager)
	{
		return;
	}
	Clock += InDeltaTime;
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	LookIn -= InDeltaTime;
	if (LookIn <= 0.f)
	{
		LookIn = FNameTagRulesRow::Get().LookEvery;
		// At a game table only the game counts (G-139), and a camera that is not in his head films something else
		const ACH_Prisoner* Me = Cast<ACH_Prisoner>(PC->GetPawn());
		const URYTactileComponent* Hands = Me ? Me->GetTactileComponent() : nullptr;
		const IRYTactileStation* Station = Hands ? Cast<IRYTactileStation>(Hands->GetActiveStation()) : nullptr;
		const bool bAway = PC->GetViewTarget() != Me || (Station && Station->TactileScreen() != ERYStationScreen::Whole);
		LookRound(bAway ? nullptr : Me, Eye);
	}
	const FVector2D Screen(MyGeometry.GetLocalSize());
	for (FRYNameTag& Tag : Tags)
	{
		Place(Tag, Eye, Screen, InDeltaTime);
	}
}
