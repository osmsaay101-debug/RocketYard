#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RYAvatarTypes.h"
#include "WBP_CharacterEditor.generated.h"

class ACharacterPreviewStage;
class UButton;
class UHorizontalBox;
class UImage;
class UPanelWidget;
class UScrollBox;
class USettingsPanelClick;
class UTextBlock;
class UVerticalBox;

/** One slider of the editor */
UCLASS()
class ROCKETYARD_API UAvatarSliderMoved : public UObject
{
	GENERATED_BODY()

public:
	TFunction<void(float)> Callback;

	UFUNCTION()
	void HandleMoved(float Value) { if (Callback) { Callback(Value); } }
};

/**
 * G-161: the character editor of the main menu: body, face, hair, beard, hats, glasses and clothes of the own prisoner. Everything it offers comes from
 * DT_AvatarParts, DT_AvatarColors and DT_AvatarPresets. Saved in the user settings; the server gets it when the player comes into a game
 * (APC_PrisonerController::Server_SetAvatar).
 */
UCLASS()
class ROCKETYARD_API UWBP_CharacterEditor : public UUserWidget
{
	GENERATED_BODY()

public:
	TFunction<void()> OnClosed;

	static UWBP_CharacterEditor* OpenFor(APlayerController* Owner, int32 ZOrder = 80);

	/** Asks once when something is not saved */
	void Close();

	void ShowCategory(int32 Index);
	void Wear(const FRYAvatar& NewLook);
	ACharacterPreviewStage* GetStage() const { return Stage; }

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void BuildLayout();
	void BuildPage();
	void MakeStage();
	void Changed(bool bRebuildPage);
	void Save();
	void Say(const FString& Text, const FLinearColor& Color);

	void AddSlider(const FString& Label, float Min, float Value, TFunction<void(float)> Set);
	void AddShape(const FString& Label, ERYAvatarShape Which);
	void AddMark(const FString& Label, ERYAvatarMark Which);
	void AddParts(const FString& Title, ERYAvatarSlot Kind);
	void AddColors(const FString& Title, ERYAvatarColor Which, bool bCanBeOwn);
	/** The colours of what is worn in this slot, as many as it has */
	void AddPartColors(ERYAvatarSlot Kind);
	void AddReadyMade();
	class UWrapBox* AddWrap(const FString& Title);
	UButton* AddTile(class UWrapBox* Wrap, const FString& Label, class UTexture2D* Icon, bool bChosen);
	void Bind(UButton* Button, TFunction<void()> Fn, bool bOfPage = true);
	FName Fresh(const TCHAR* Base);

	FRYAvatar Look;
	FRYAvatar Saved;
	int32 Category = 0;
	int32 Clip = 0;
	int32 NextName = 0;
	bool bAsked = false;
	bool bTurning = false;

	UPROPERTY(Transient)
	TObjectPtr<ACharacterPreviewStage> Stage;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Picture;

	UPROPERTY(Transient)
	TObjectPtr<UScrollBox> Page;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Status;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UButton>> CategoryButtons;

	/** Handlers of the frame, and of the page that is open (thrown away with it) */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> FrameHandlers;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> PageHandlers;
};
